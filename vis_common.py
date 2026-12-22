#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Shared pieces of the TRML talk visualisations.

  * the run list: every directory named in ../trml_analysis_runs.md (the 332
    ``no_thermostat_double_anchor_no_floor`` runs: the Da scans at N = 40, the
    resolution ladders and the shear-Mach test), each described by its own
    idefix.ini (kappa, N, M, units, grid);
  * reading a dump: the four fields over a window in z, and the layer
    midpoint z_mid, found as in theory-scripts/trml_common.py: the first plane,
    counted from the cold side, whose median temperature exceeds
    sqrt(T_cl T_hot) = 1e5 K;
  * the four fields and how each is drawn: temperature T [K]; pressure p/k_B
    [K cm^-3] from PRS and the run's own [Units]; the passive scalar TR0
    (1 = hot origin, 0 = cold origin); the cooling emissivity
    eps = n_H^2 Lambda(T) [erg s^-1 cm^-3] = E_dot_cool / (cell volume in cm^3);
  * the dark and light themes (the palette of theory-scripts/trml_common.py),
    the colour maps of each field in each theme, and slide typography.
"""

import json
import math
import os
import re
import glob
import functools

import numpy as np
import h5py

VIS_DIR = os.path.dirname(os.path.abspath(__file__))
PYDIR = os.path.dirname(VIS_DIR)
TRML = os.path.dirname(PYDIR)
RUN_LIST = os.path.join(PYDIR, "trml_analysis_runs.md")
OUT = VIS_DIR
CACHE = os.path.join(VIS_DIR, "cache")

# physics (as theory-scripts/trml_common.py)
KB = 1.380649e-16
MP = 1.6726e-24
MU = 0.609
CHI = 100.0
TCL = 1.0e4
THOT = CHI * TCL
TMIX = math.sqrt(TCL * THOT)
T_SP_REF = 8.0e4
KAPPA_SP = 5.7e-7 * T_SP_REF ** 2.5
TCC_CODE = math.sqrt(CHI)          # t_cc in code time (L = v_sh = 1 in every run's units)
GAMMA = 5.0 / 3.0
CS_HOT = math.sqrt(GAMMA * KB * CHI * TCL / (MU * MP))     # c_s,hot = sqrt(gamma k_B chi T_cl / (mu m_p)) [cm/s]
L_PC = 3.086e20 / 3.086e18         # box width L in pc (length unit 3.086e20 cm)
DAN = "no_thermostat_double_anchor_no_floor"
FONT_DIR = os.path.join(VIS_DIR, "fonts")


def register_fonts():
    """Open Sans for matplotlib and PIL on any node: the copies in fonts/ are
    added when the system's are absent (the compute nodes have none).  Entries
    of a font cache built on another machine whose files are missing here are
    dropped first, so that findfont never returns a path this node lacks."""
    from matplotlib import font_manager as fm
    fm.fontManager.ttflist = [f for f in fm.fontManager.ttflist if os.path.isfile(f.fname)]
    have = {os.path.basename(f.fname) for f in fm.fontManager.ttflist}
    for path in sorted(glob.glob(os.path.join(FONT_DIR, "*.ttf"))):
        if os.path.basename(path) not in have:
            fm.fontManager.addfont(path)


register_fonts()


def shard(items, spec, cost=None, name=None):
    """The part `spec` = "i/n" (0 <= i < n) of `items`: the items sorted by
    decreasing cost (then name) and dealt out in turn, so the n parts take about
    the same time.  The parts depend only on `items`, never on what is already
    done, so array tasks that start at different times never overlap."""
    if not spec:
        return list(items)
    i, n = (int(x) for x in spec.split("/"))
    if not 0 <= i < n:
        raise ValueError(f"shard {spec}: need 0 <= i < n")
    cost = cost or (lambda x: 0.0)
    name = name or str
    order = sorted(items, key=lambda x: (-cost(x), name(x)))
    return order[i::n]


# ----------------------------------------------------------------------------
# run list
# ----------------------------------------------------------------------------
def read_ini(path):
    """Every key of a run's idefix.ini -> list of words (first occurrence)."""
    out = {}
    with open(os.path.join(path, "idefix.ini")) as fh:
        for line in fh:
            w = line.split()
            if len(w) >= 2 and not w[0].startswith(("#", "[")):
                out.setdefault(w[0], w[1:])
    return out


class RunInfo:
    """One run of the list: where it is, what its ini says, where its pictures go."""

    def __init__(self, rel, kind):
        self.rel = rel.rstrip("/")
        self.path = os.path.join(TRML, self.rel)
        self.real = os.path.realpath(self.path)
        self.kind = kind                       # 'dascan', 'res' or 'mach'
        ini = read_ini(self.path)
        g1, g2, g3 = ini["X1-grid"], ini["X2-grid"], ini["X3-grid"]
        self.nx, self.ny, self.nz = int(g1[2]), int(g2[2]), int(g3[2])
        self.x0, self.x1 = float(g1[1]), float(g1[4])
        self.y0, self.y1 = float(g2[1]), float(g2[4])
        self.z0, self.z1 = float(g3[1]), float(g3[4])
        self.dx = (self.x1 - self.x0) / self.nx
        self.dy = (self.y1 - self.y0) / self.ny
        self.dz = (self.z1 - self.z0) / self.nz
        self.N = self.nx
        self.length_unit = float(ini["length"][0])
        self.velocity_unit = float(ini["velocity"][0])
        self.density_unit = float(ini["density"][0])
        self.p_kb = self.density_unit * self.velocity_unit ** 2 / KB   # PRS -> p/k_B
        self.v_cs = self.velocity_unit / CS_HOT                        # VX -> v / c_s,hot (= the shear Mach M)
        self.dV_cm3 = self.dx * self.dy * self.dz * self.length_unit ** 3
        self.kappa = (float(ini["kappa_0"][0]) / KAPPA_SP
                      if "TDiffusion" in ini and "kappa_0" in ini else 0.0)
        self.M = float(ini.get("mach_r", ["0.6653324"])[0])
        m = re.search(r"Da[-_](?:fix-)?([0-9.eE+-]+)/", self.rel + "/")
        self.Da = float(m.group(1))
        self.tstop = float(ini["tstop"][0])

    # ------------------------------------------------------------------ names
    @property
    def ktag(self):
        return "0" if self.kappa == 0 else f"{self.kappa:.4g}"

    @property
    def tag(self):
        return f"k{self.ktag}_Da{self.Da:.4g}_N{self.N}_M{self.M:.3g}"

    @property
    def outdir(self):
        sub = {"dascan": os.path.join("da-scans", f"kappa_{self.ktag}"),
               "res": "resolution", "mach": "shear"}[self.kind]
        return os.path.join(OUT, "runs", sub, self.tag)

    def label(self, short=False):
        """Run parameters for a slide (mathtext)."""
        k = r"\kappa = 0" if self.kappa == 0 else rf"\kappa = {fmt_num(self.kappa)}\,\kappa_\mathrm{{Sp}}"
        sep = r",\ " if short else r"\quad "
        return (rf"${k}{sep}\mathrm{{Da}} = {fmt_num(self.Da)}{sep}N = {self.N}"
                rf"{sep}\mathcal{{M}} = {self.M:.3g}$")

    def dumps(self):
        return sorted(glob.glob(os.path.join(self.path, "xdmf", "data.*.flt.h5")))

    def __repr__(self):
        return f"RunInfo({self.tag}, {self.kind}, {self.rel})"


@functools.lru_cache(maxsize=1)
def run_list():
    """All runs of trml_analysis_runs.md, links resolved, each listed once.

    Returns (runs, ladders): runs is the list of distinct RunInfo (Da scans,
    ladder rungs that are not links, shear runs); ladders maps
    (kappa, Da) -> [RunInfo sorted by N], the N_40 links included as the
    Da-scan run they point to.
    """
    text = open(RUN_LIST).read()
    rels = re.findall(r"([A-Za-z0-9_.+\-/]+/" + DAN + r")", text)
    rels = list(dict.fromkeys(r for r in rels if os.path.isdir(os.path.join(TRML, r))))
    by_real, runs = {}, []
    ladder_members = []
    for rel in rels:
        if rel.startswith("res-dep-Q/"):
            ladder_members.append(rel)
            continue
        kind = "mach" if rel.startswith("runs-0.5X-mach-dan/") else "dascan"
        r = RunInfo(rel, kind)
        by_real[r.real] = r
        runs.append(r)
    ladders = {}
    for rel in ladder_members:
        real = os.path.realpath(os.path.join(TRML, rel))
        r = by_real.get(real)
        if r is None:
            r = RunInfo(rel, "res")
            by_real[real] = r
            runs.append(r)
        ladders.setdefault((round(r.kappa, 4), r.Da), []).append(r)
    for v in ladders.values():
        v.sort(key=lambda r: r.N)
    return runs, ladders


def select(runs, kind=None, kappa=None, Da=None, N=None, M=None, rtol=2e-3):
    """Runs matching every given value (floats compared to rtol)."""
    def close(a, b):
        return abs(a - b) <= rtol * max(abs(a), abs(b), 1e-30)
    out = []
    for r in runs:
        if kind is not None and r.kind != kind:
            continue
        if kappa is not None and not close(r.kappa, kappa):
            continue
        if Da is not None and not close(r.Da, Da):
            continue
        if N is not None and r.N != N:
            continue
        if M is not None and not close(r.M, M):
            continue
        out.append(r)
    return out


def fmt_num(x, sig=4):
    """A number as it reads on a slide (mathtext): 1465, 14.65, 0.1465, 7.3\\times10^5."""
    if x == 0:
        return "0"
    e = math.floor(math.log10(abs(x)))
    if -1 <= e <= 3:
        s = f"{x:.{max(sig, e + 1)}g}"
        return s
    m = x / 10 ** e
    ms = f"{m:.{sig}g}"
    if ms == "10":
        ms, e = "1", e + 1
    return rf"{ms}\times10^{{{e}}}" if ms != "1" else rf"10^{{{e}}}"


# ----------------------------------------------------------------------------
# reading
# ----------------------------------------------------------------------------
FIELDS_RAW = {"T": "temp_K", "P": "PRS", "tracer": "TR0", "vx": "VX1", "edot": "E_dot_cool"}


def _tsgroup(f):
    return f[next(k for k in f.keys() if k.startswith("Timestep"))]


def dump_time(fn):
    with h5py.File(fn, "r") as f:
        return float(_tsgroup(f).attrs["time"])


def z_centres(run):
    return run.z0 + (np.arange(run.nz) + 0.5) * run.dz


def zmid_from_T(T, z):
    """First plane from the cold side whose median T exceeds T_mix."""
    med = np.median(T.reshape(T.shape[0], -1), axis=1)
    k = int(np.argmax(med > TMIX))
    return float(z[k]) if k > 0 else float(np.mean(z))


def zmid_track(run, smooth=9):
    """z_mid of every dump (as in read_window, from a plane-strided read of
    T in z = 4-16) and a smoothed copy for moving windows and cameras.

    Cached in cache/<tag>_zmid.npz.  Returns (t_code, zmid, zmid_smooth)."""
    os.makedirs(CACHE, exist_ok=True)
    fn_cache = os.path.join(CACHE, f"{run.tag}_zmid.npz")
    files = run.dumps()
    if os.path.exists(fn_cache):
        c = np.load(fn_cache)
        if len(c["t"]) == len(files):
            return c["t"], c["zmid"], c["zmid_s"]
    z = z_centres(run)
    ks0, ks1 = np.searchsorted(z, 4.0), np.searchsorted(z, 16.0)
    zs = max(1, run.nz // 800)                 # every plane at N = 40, every 2nd at 80, ...
    xs = max(1, run.nx // 40)
    ts, zm = [], []
    for fn in files:
        with h5py.File(fn, "r") as f:
            g = _tsgroup(f)
            ts.append(float(g.attrs["time"]))
            T = g["vars"]["temp_K"][ks0:ks1:zs]
            zm.append(zmid_from_T(T[:, ::xs, ::xs], z[ks0:ks1:zs]))
    ts, zm = np.array(ts), np.array(zm)
    k = min(smooth, len(zm) - (len(zm) + 1) % 2)
    if k >= 3:
        pad = np.pad(zm, k // 2, mode="edge")
        zs_ = np.convolve(pad, np.ones(k) / k, mode="valid")
    else:
        zs_ = zm.copy()
    np.savez(fn_cache, t=ts, zmid=zm, zmid_s=zs_)
    return ts, zm, zs_


def read_window(run, fn, half=3.6, search=(4.0, 16.0), fields=("T", "P", "tracer", "vx", "edot"),
                zmid=None):
    """The fields of one dump over z_mid +- half (z_mid found in `search`).

    Returns a dict: t (code), t_tcc, zmid, z (window plane centres), and one
    array [z, y, x] per field, converted: T [K], P = p/k_B [K cm^-3],
    tracer, vx = v_x / c_s,hot, edot = n_H^2 Lambda [erg s^-1 cm^-3] (float32).
    """
    z = z_centres(run)
    with h5py.File(fn, "r") as f:
        g = _tsgroup(f)
        t = float(g.attrs["time"])
        v = g["vars"]
        if zmid is None:
            ks0, ks1 = np.searchsorted(z, search[0]), np.searchsorted(z, search[1])
            Ts = v["temp_K"][ks0:ks1]
            step = max(1, run.nx // 64)          # the median of a subsample of each plane
            zmid = zmid_from_T(Ts[:, ::step, ::step], z[ks0:ks1])
        k0 = max(0, int(np.floor((zmid - half - run.z0) / run.dz)))
        k1 = min(run.nz, int(np.ceil((zmid + half - run.z0) / run.dz)) + 1)
        out = dict(t=t, t_tcc=t / TCC_CODE, zmid=zmid, z=z[k0:k1], k0=k0, k1=k1)
        for name in fields:
            a = v[FIELDS_RAW[name]][k0:k1]
            if name == "P":
                a = (a.astype(np.float64) * run.p_kb).astype(np.float32)
            elif name == "edot":
                a = (a.astype(np.float64) / run.dV_cm3).astype(np.float32)
            elif name == "vx":
                a = (a.astype(np.float64) * run.v_cs).astype(np.float32)
            out[name] = a
    return out


# ----------------------------------------------------------------------------
# fields: scalings, ranges, labels
# ----------------------------------------------------------------------------
P0_KB = CHI * TCL * 1.6297814e-28 / (MU * MP)          # 160 K cm^-3, the initial pressure


class FieldSpec:
    """How a field is coloured: the scalar s = transform(field) that colour maps
    act on, the range [vmin, vmax] of s, and its ticks (positions in s)."""

    def __init__(self, key, name, symbol, unit, transform, vmin, vmax, ticks, ticklabels,
                 note=""):
        self.key, self.name, self.symbol, self.unit = key, name, symbol, unit
        self.transform, self.vmin, self.vmax = transform, vmin, vmax
        self.ticks, self.ticklabels, self.note = ticks, ticklabels, note

    def scalar(self, a, floor=None):
        """The coloured scalar of the field values `a` (float32); zeros of the
        log fields (no emission) go to `floor`, by default 3 below vmin."""
        a = np.asarray(a, np.float64)
        if self.transform == "log":
            lo = (self.vmin if self.vmin is not None else -40.0) - 3.0 if floor is None else floor
            with np.errstate(divide="ignore", invalid="ignore"):
                s = np.where(a > 0, np.log10(np.where(a > 0, a, 1.0)), lo)
            return np.maximum(s, lo).astype(np.float32)
        if callable(self.transform):
            return self.transform(a).astype(np.float32)
        return a.astype(np.float32)

    @property
    def cbar_label(self):
        return f"{self.name}  {self.symbol}" + (f" [{self.unit}]" if self.unit else "")


def _logticks(vals):
    return [math.log10(v) for v in vals]


# pressure: log10(p/k_B) about the initial 160 K cm^-3, stretched with asinh so
# that the few-per-cent fluctuations of weakly cooling layers show while the
# factor-of-5 dips and peaks of strongly cooling ones still fit:
#   s = asinh(log10(p/p0) / W) / asinh(H / W),  s in [-1, 1]
P_HALF_DEX = 0.7            # |log10(p/p0)| at the ends of the scale (p0/5 .. 5 p0)
P_SOFT_DEX = 0.06           # below this the scale is ~linear in log p (~15 %)


def p_stretch(logp):
    return np.arcsinh((np.asarray(logp, np.float64) - math.log10(P0_KB)) / P_SOFT_DEX) \
        / math.asinh(P_HALF_DEX / P_SOFT_DEX)


def _p_transform(p):
    with np.errstate(divide="ignore", invalid="ignore"):
        return p_stretch(np.log10(np.maximum(p, 1e-30)))


_PT = [40, 80, 120, 160, 200, 320, 640]

# shear velocity v_x / c_s,hot: the bulk phases move at +-M/2 (cold +x, hot -x;
# M = 0.0665 ... 0.92 over the runs), so one scale for every run, stretched
# with asinh so that the +-0.03 of the slowest shear shows while the +-0.46
# of the fastest still fits:  s = asinh(v / VX_SOFT) / asinh(VX_HALF / VX_SOFT)
VX_HALF = 0.6               # |v_x| / c_s,hot at the ends of the scale
VX_SOFT = 0.05              # below this the scale is ~linear


def vx_stretch(v):
    return np.arcsinh(np.asarray(v, np.float64) / VX_SOFT) / math.asinh(VX_HALF / VX_SOFT)


def vx_unstretch(s):
    return VX_SOFT * np.sinh(np.asarray(s, np.float64) * math.asinh(VX_HALF / VX_SOFT))


_VT = [-0.6, -0.3, -0.1, -0.03, 0.0, 0.03, 0.1, 0.3, 0.6]
_VT_SHORT = [-0.3, -0.1, 0.0, 0.1, 0.3]
FIELD_T = FieldSpec("T", "Temperature", r"$T$", "K", "log", 3.8, 6.2,
                    _logticks([1e4, 1e5, 1e6]), [r"$10^4$", r"$10^5$", r"$10^6$"])
FIELD_P = FieldSpec("P", "Pressure", r"$p/k_\mathrm{B}$", r"K cm$^{-3}$", _p_transform, -1.0, 1.0,
                    [float(p_stretch(math.log10(v))) for v in _PT], [str(v) for v in _PT],
                    note="asinh-stretched about 160 K cm^-3")
FIELD_TR = FieldSpec("tracer", "Passive scalar", r"$C_\mathrm{hot}$", "", None, 0.0, 1.0,
                     [0, 0.25, 0.5, 0.75, 1.0], ["0", "0.25", "0.5", "0.75", "1"])
FIELD_VX = FieldSpec("vx", "Velocity", r"$v_x/c_\mathrm{s,hot}$", "", vx_stretch, -1.0, 1.0,
                     [float(vx_stretch(v)) for v in _VT],
                     [("\u2212" if v < 0 else "") + f"{abs(v):g}" for v in _VT],
                     note="asinh-stretched about 0")
FIELD_E = FieldSpec("edot", "Cooling emissivity", r"$n_\mathrm{H}^2\Lambda$",
                    r"erg s$^{-1}$ cm$^{-3}$", "log", None, None, None, None)
FIELDS = {f.key: f for f in (FIELD_T, FIELD_P, FIELD_TR, FIELD_VX, FIELD_E)}
# the ticks of short colour bars (the slide's strips), where a field's full set crowds
_PT_SHORT = [40, 80, 160, 320, 640]
SHORT_TICKS = {"vx": ([float(vx_stretch(v)) for v in _VT_SHORT],
                      [("\u2212" if v < 0 else "") + f"{abs(v):g}" for v in _VT_SHORT]),
               "P": ([float(p_stretch(math.log10(v))) for v in _PT_SHORT], [str(v) for v in _PT_SHORT])}
FIELD_ORDER = ("T", "P", "tracer", "vx", "edot")

EDOT_DECADES = 4.0


def edot_range(eps, decades=EDOT_DECADES, pct=99.9):
    """(vmin, vmax) of log10 eps: the top at the pct-th percentile of the
    emitting cells, rounded up to 0.5 dex, the bottom `decades` below."""
    e = np.asarray(eps)
    e = e[e > 0]
    if e.size == 0:
        return -30.0, -30.0 + decades
    top = math.ceil(2.0 * math.log10(np.percentile(e, pct))) / 2.0
    return top - decades, top


def common_erange(ranges):
    """One emissivity scale for runs shown together (a 3D pair, a comparison
    set): from the lowest run's bottom (its top - EDOT_DECADES) to the highest
    top, so that every run's own range lies inside it and all share one
    colour bar."""
    ranges = [tuple(r) for r in ranges]
    return (min(r[0] for r in ranges), max(r[1] for r in ranges))


def edot_ticks(vmin, vmax):
    ticks = list(range(int(math.ceil(vmin)), int(math.floor(vmax)) + 1))
    return ticks, [rf"$10^{{{t}}}$" for t in ticks]


# ----------------------------------------------------------------------------
# themes
# ----------------------------------------------------------------------------
THEMES = {
    "dark": dict(bg="#1a1a19", bg_vr=("#262624", "#0b0b0a"), ink="#f0efec", ink2="#c3c2b7",
                 muted="#898781", grid="#2c2c2a", axis="#5a5954", box="#c3c2b7"),
    "light": dict(bg="#fcfcfb", bg_vr=("#ffffff", "#e9e8e3"), ink="#0b0b0b", ink2="#52514e",
                  muted="#898781", grid="#e1e0d9", axis="#a3a29a", box="#52514e"),
}

# colour maps of each field in each theme (matplotlib or cmasher names)
# Colour maps.  Every map's two ends must differ clearly (the lowest and the
# highest value never share a colour, nor do they on the light theme's pastel
# walls): check_colormaps() enforces it.  Maps whose ends both fade to black
# (cmr.fusion_r, cmr.pride) are used as slices: (name, lo, hi).
CMAPS = {
    "dark": {"T": ("cmr.fusion_r", 0.16, 0.84), "P": "cmr.iceburn",
             "tracer": ("cmr.pride", 0.16, 0.76), "vx": "cmr.watermelon", "edot": "cmr.ember"},
    "light": {"T": "RdYlBu_r", "P": "PuOr_r", "tracer": ("cmr.pride", 0.16, 0.76), "vx": "PiYG_r",
              "edot": ("cmr.sunburst_r", 0.0, 0.7)},
}


@functools.lru_cache(maxsize=64)
def _cmap(spec):
    import matplotlib
    import cmasher as cmr  # registers the cmr.* maps
    if isinstance(spec, tuple):                 # (name, lo, hi): a slice of a map
        name, lo, hi = spec
        return cmr.get_sub_cmap(name, lo, hi, N=1024)
    return matplotlib.colormaps[spec]


def cmap(theme, key):
    return _cmap(CMAPS[theme][key])


# Colour-bar ticks: drawn inside the bar from the long edge that carries the
# tick labels, major ones `major` of the bar's thickness long, minor ones
# `minor`; lines `width` of the thickness wide (kept within [wmin, wmax] pt).
# Each tick is near-black or near-white, whichever contrasts more with the
# bar's colour at its place.
CBAR_TICKS = dict(major=0.55, minor=0.33, width=0.2, wmin=1.6, wmax=3.0, dark="#101010", light="#ffffff",
                  alpha=0.95, pad=4.0)


def _rel_luminance(rgb):
    c = np.asarray(rgb, float)[..., :3]
    lin = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    return float(lin @ np.array([0.2126, 0.7152, 0.0722]))


def tick_ink(rgb, st=CBAR_TICKS):
    """Near-black or near-white, whichever has the larger contrast ratio
    with the colour rgb (WCAG: (L1 + 0.05) / (L2 + 0.05))."""
    y = _rel_luminance(rgb)
    return st["dark"] if (y + 0.05) / 0.05 >= 1.05 / (y + 0.05) else st["light"]


def inward_ticks(cb, st=CBAR_TICKS):
    """Redraw the ticks of colour bar cb inside the bar, from the long edge
    that carries the tick labels, each in the ink that contrasts with the
    bar's colour at its place (tick_ink), so every tick shows on every part of
    every colour map.  The axis' own tick marks are hidden; their labels stay,
    st['pad'] pt from the bar.  Call it after the ticks are set."""
    import matplotlib.transforms as mtransforms
    from matplotlib.collections import LineCollection
    from matplotlib.colors import to_rgba
    ax = cb.ax
    horiz = cb.orientation == "horizontal"
    axis = ax.xaxis if horiz else ax.yaxis
    bb = ax.get_position()
    wi, hi = ax.figure.get_size_inches()
    thick = (bb.height * hi if horiz else bb.width * wi) * 72.0           # pt
    lw = float(np.clip(st["width"] * thick, st["wmin"], st["wmax"]))
    tr = (mtransforms.blended_transform_factory(ax.transData, ax.transAxes) if horiz else
          mtransforms.blended_transform_factory(ax.transAxes, ax.transData))
    lo, hi_ = sorted(ax.get_xlim() if horiz else ax.get_ylim())
    tol = 1e-9 * max(1.0, abs(hi_ - lo))
    # the labelled edge: 0 (bottom, left) or 1 (top, right) in axes units
    side = axis.get_ticks_position()
    edge = 1.0 if side in (("top",) if horiz else ("right", "default")) else 0.0
    for locs, frac, w in ((axis.get_majorticklocs(), st["major"], lw),
                          (axis.get_minorticklocs(), st["minor"], 0.7 * lw)):
        segs, cols = [], []
        for v in locs:
            if not lo - tol <= v <= hi_ + tol:
                continue
            c = to_rgba(tick_ink(cb.cmap(cb.norm(v)), st), st["alpha"])
            e0, e1 = (edge, frac) if edge == 0.0 else (1.0 - frac, 1.0)
            segs.append([(v, e0), (v, e1)] if horiz else [(e0, v), (e1, v)])
            cols.append(c)
        if segs:
            ax.add_collection(LineCollection(segs, colors=cols, linewidths=w, capstyle="butt",
                                             transform=tr, zorder=3.5))
    axis.set_tick_params(which="both", length=0, pad=st["pad"])


def _srgb_to_lab(c):
    c = np.asarray(c, float)[..., :3]
    lin = np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
    m = np.array([[0.4124564, 0.3575761, 0.1804375], [0.2126729, 0.7151522, 0.0721750],
                  [0.0193339, 0.1191920, 0.9503041]])
    xyz = lin @ m.T / np.array([0.95047, 1.0, 1.08883])
    f = np.where(xyz > (6 / 29) ** 3, np.cbrt(xyz), xyz / (3 * (6 / 29) ** 2) + 4 / 29)
    return np.array([116 * f[1] - 16, 500 * (f[0] - f[1]), 200 * (f[1] - f[2])])


def delta_e2000(c1, c2):
    """CIEDE2000 colour difference of two sRGB colours (about 2: just noticeable)."""
    L1, a1, b1 = _srgb_to_lab(c1)
    L2, a2, b2 = _srgb_to_lab(c2)
    cb = 0.5 * (math.hypot(a1, b1) + math.hypot(a2, b2))
    g = 0.5 * (1 - math.sqrt(cb ** 7 / (cb ** 7 + 25 ** 7)))
    a1, a2 = (1 + g) * a1, (1 + g) * a2
    c1p, c2p = math.hypot(a1, b1), math.hypot(a2, b2)
    h1, h2 = math.degrees(math.atan2(b1, a1)) % 360, math.degrees(math.atan2(b2, a2)) % 360
    dh = h2 - h1
    dh = dh - 360 if dh > 180 else (dh + 360 if dh < -180 else dh)
    dH = 2 * math.sqrt(c1p * c2p) * math.sin(math.radians(dh / 2))
    lb, cbp = 0.5 * (L1 + L2), 0.5 * (c1p + c2p)
    hb = 0.5 * (h1 + h2) if abs(h1 - h2) <= 180 else 0.5 * (h1 + h2 + 360)
    t = (1 - 0.17 * math.cos(math.radians(hb - 30)) + 0.24 * math.cos(math.radians(2 * hb))
         + 0.32 * math.cos(math.radians(3 * hb + 6)) - 0.2 * math.cos(math.radians(4 * hb - 63)))
    sl = 1 + 0.015 * (lb - 50) ** 2 / math.sqrt(20 + (lb - 50) ** 2)
    sc, sh = 1 + 0.045 * cbp, 1 + 0.015 * cbp * t
    rt = (-2 * math.sqrt(cbp ** 7 / (cbp ** 7 + 25 ** 7))
          * math.sin(math.radians(60 * math.exp(-((hb - 275) / 25) ** 2))))
    dl, dc = L2 - L1, c2p - c1p
    return math.sqrt((dl / sl) ** 2 + (dc / sc) ** 2 + (dH / sh) ** 2 + rt * (dc / sc) * (dH / sh))


def check_colormaps(min_de=35.0, min_de_walls=20.0, wall_lift=0.6):
    """Raise if any field's map gives its lowest and highest values similar
    colours (CIEDE2000 below min_de), or the light theme's pastel walls do
    (below min_de_walls).  Returns {(theme, key): (dE, dE_walls)}."""
    out, bad = {}, []
    for theme in CMAPS:
        for key in CMAPS[theme]:
            cm = cmap(theme, key)
            lo, hi = np.array(cm(0.0))[:3], np.array(cm(1.0))[:3]
            de = delta_e2000(lo, hi)
            dw = delta_e2000(1 - (1 - lo) * (1 - wall_lift), 1 - (1 - hi) * (1 - wall_lift))
            out[(theme, key)] = (de, dw)
            if de < min_de or (theme == "light" and dw < min_de_walls):
                bad.append(f"{theme}/{key} {CMAPS[theme][key]}: ends dE {de:.1f}, walls {dw:.1f}")
    if bad:
        raise ValueError("colour maps whose ends look alike: " + "; ".join(bad))
    return out


def setup_mpl(theme, base=11.0):
    """Matplotlib for slides: Open Sans, the theme's inks, no grid."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    th = THEMES[theme]
    plt.rcParams.update({
        "font.family": "Open Sans", "font.size": base,
        "mathtext.fontset": "custom", "mathtext.rm": "Open Sans",
        "mathtext.it": "Open Sans:italic", "mathtext.bf": "Open Sans:bold",
        "mathtext.sf": "Open Sans", "mathtext.cal": "stixsans:italic", "mathtext.fallback": "stixsans",
        "figure.facecolor": th["bg"], "axes.facecolor": th["bg"],
        "savefig.facecolor": th["bg"], "text.color": th["ink"],
        "axes.labelcolor": th["ink"], "axes.edgecolor": th["axis"],
        "xtick.color": th["ink2"], "ytick.color": th["ink2"],
        "axes.titlecolor": th["ink"], "axes.grid": False,
        "axes.linewidth": 0.8, "xtick.major.width": 0.8, "ytick.major.width": 0.8,
        "xtick.labelsize": base * 0.85, "ytick.labelsize": base * 0.85,
        "axes.labelsize": base, "axes.titlesize": base * 1.05,
        "image.interpolation": "nearest", "savefig.dpi": 160,
    })
    return plt


@functools.lru_cache(maxsize=32)
def vr_background(theme, h, w):
    """A soft radial gradient behind the volume renderings, RGB float (cached; do not modify)."""
    from matplotlib.colors import to_rgb
    c0, c1 = (np.array(to_rgb(c)) for c in THEMES[theme]["bg_vr"])
    yy, xx = np.mgrid[0:h, 0:w]
    r = np.hypot((xx - 0.5 * w) / (0.62 * w), (yy - 0.47 * h) / (0.62 * w))
    f = np.clip(r, 0, 1) ** 1.6
    return (c0[None, None] * (1 - f[..., None]) + c1[None, None] * f[..., None]).astype(np.float32)


# ----------------------------------------------------------------------------
# what is out of date
# ----------------------------------------------------------------------------
# A product made before its kind's date here is made again (no --overwrite
# needed; finished products after it are kept, so resubmitting resumes).
# Since 21 Dec 2026 (14:22) every product is out of date: the fifth field
# v_x / c_s,hot, the velocity streamlines (slices) and tubes (3D) with one
# arrowhead at each line's middle, and the colour bars' inward ticks.
# STALE_STILLS[kind]: the stills of that kind that have to be newer than the
# date (a file not starting with one of the prefixes only has to exist);
# "" matches every file.
import datetime as _dt
STALE_BEFORE = {"movie": _dt.datetime.fromisoformat("2026-12-21T14:22:00+01:00").timestamp(),
                "still": _dt.datetime.fromisoformat("2026-12-21T14:22:00+01:00").timestamp(),
                "compare_still": _dt.datetime.fromisoformat("2026-12-21T14:22:00+01:00").timestamp()}
STALE_STILLS = {"still": ("",), "compare_still": ("",)}


def up_to_date(path, kind):
    """True if `path` exists and is no older than its kind's STALE_BEFORE
    (kind 'movie', 'still' or 'compare_still'; a still not named in
    STALE_STILLS[kind] only has to exist)."""
    if not os.path.exists(path):
        return False
    if kind in STALE_STILLS and not os.path.basename(path).startswith(STALE_STILLS[kind]):
        return True
    return os.path.getmtime(path) >= STALE_BEFORE[kind]


# ----------------------------------------------------------------------------
# the movies' title card: the title and the simulation parameters
# ----------------------------------------------------------------------------
TITLE = "Turbulent Radiative Mixing Layer"
DOT = "   \u00b7   "                                # between two parameters


def dotted(mtext):
    """Parameters written as one mathtext string, separated by ',\\ \\ ' or
    '\\quad ', as separate mathtext pieces joined by middle dots."""
    s = mtext.strip()
    if s.startswith("$") and s.endswith("$"):
        s = s[1:-1]
    parts = [p.strip() for p in re.split(r",\\ \\ |\\quad ", s) if p.strip()]
    return DOT.join(f"${p}$" for p in parts)


def run_card(run):
    """A run's parameters for its title card: kappa, Da, N, Mach."""
    return dotted(run.label())


def vary_card(labels, sep="  vs  "):
    """The parameter that differs between runs, from their labels ('$name =
    value$'): two runs 'name = a  vs  b', more 'name = first ... last'."""
    names, vals = [], []
    for lab in labels:
        s = lab.strip().strip("$")
        name, val = s.split(" = ", 1)
        names.append(name)
        vals.append(val)
    if len(set(names)) != 1:
        return sep.join(labels)
    if len(vals) == 2:
        return f"${names[0]} = {vals[0]}${sep}${vals[1]}$"
    return f"${names[0]} = {vals[0]}$  \u2026  ${vals[-1]}$"


def set_card(labels, fixed):
    """Title-card parameters of runs side by side: what differs, then the
    fixed parameters (mathtext with ',\\ \\ ' separators)."""
    return vary_card(labels) + DOT + dotted(fixed)


def save_json(path, obj):
    with open(path, "w") as fh:
        json.dump(obj, fh, indent=1, default=float)
