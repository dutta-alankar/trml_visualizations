#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Looks of the volume renderings: transfer functions per field and theme,
camera views of the TRML box, and the box outline and labels drawn on top.

Every look renders the box cut to a window in z about the layer midpoint
z_mid (the full 1 L x 1 L cross-section, periodic in x and y).  The colours
of a look are those of the field's colour map at the same values, so the
colour bars of the slice figures read the renderings too.

  T        translucent isosurfaces of T: the cold-gas surface (2e4 K, nearly
           opaque), 1e5 K and 4e5 K shells, with Phong lighting; mixed-gas
           haze between 3e4 and 5e5 K
  P        haze where p/k_B departs from 160 K cm^-3 (opacity rising with
           |log p/p0|): dips blue, compressions orange
  tracer   haze of mixed gas (opacity ~ sin^2(pi C_hot)) and the C_hot = 0.5
           surface
  vx       v_x / c_s,hot: haze where the flow is part way between the two
           bulk speeds +-M/2 (opacity ~ sin^2(pi |v_x| / (M/2))) and the two
           sheets where it has reached half the bulk speed (+x on the cold
           side, -x on the hot side)
  edot     emission-absorption of n_H^2 Lambda (opacity rising as the cube of
           log eps across its 4-dex range): the glowing radiating sheets
  glow     the cold-gas surface (T = 2e4 K) with the emissivity glowing on it
"""

import math

import numpy as np

import vis_common as vc
import vr

# ----------------------------------------------------------------------------
# views: (z window about z_mid, up vector, azimuth, elevation, roll, fov, fill)
# ----------------------------------------------------------------------------
VIEWS = {
    # the box lying along the screen, cold end lower left, hot end upper right
    "hero": dict(z=(-2.2, 1.6), up=(1, 0, 0), az=32, el=24, roll=-17, fov=24, fill=0.93),
    # the same, nearly side-on
    "side": dict(z=(-2.2, 1.6), up=(1, 0, 0), az=10, el=14, roll=0, fov=22, fill=0.94),
    # a long box lying across a strip, nearly side-on, a sliver of its top in view
    # (the five-field slide: one strip per field, as on the slice slide)
    "strip": dict(z=(-3.5, 3.5), up=(1, 0, 0), az=8, el=15, roll=0, fov=14, fill=0.97),
    # standing, hot on top, seen from a corner (for side-by-side comparisons)
    "upright": dict(z=(-1.4, 1.1), up=(0, 0, 1), az=38, el=16, roll=0, fov=24, fill=0.93),
    # standing, seen from below (the cold side): the radiating underside of the
    # cold-gas surface, for the glow look in comparisons
    "upright_cold": dict(z=(-1.4, 1.1), up=(0, 0, 1), az=38, el=-16, roll=0, fov=24, fill=0.93),
    # standing and tall (4 L), for comparisons of five or more runs in narrow columns
    "column": dict(z=(-2.4, 1.6), up=(0, 0, 1), az=38, el=16, roll=0, fov=24, fill=0.95),
    "column_cold": dict(z=(-2.4, 1.6), up=(0, 0, 1), az=38, el=-16, roll=0, fov=24, fill=0.95),
    # from the hot side down onto the cold-gas surface
    "terrain": dict(z=(-1.2, 1.5), up=(0, 0, 1), az=28, el=52, roll=0, fov=30, fill=0.93),
    # as hero, but from the cold side (the emission sits on the cold side of
    # the 2e4 K surface, so this is the view of the glow look)
    "hero_cold": dict(z=(-2.2, 1.6), up=(1, 0, 0), az=-32, el=24, roll=17, fov=24, fill=0.93),
    # looking along the shear (down x), the layer edge-on in the middle
    "shear": dict(z=(-2.2, 1.6), up=(0, 1, 0), az=0, el=0, roll=0, fov=22, fill=0.94,
                  dir=(1.0, 0.32, 0.22)),
}
# the movies' zoom variants: the box cut to (z - z_mid)/L in [-1.8, 1]
ZOOM_Z = (-1.8, 1.0)
VIEWS["hero_zoom"] = dict(VIEWS["hero"], z=ZOOM_Z)
VIEWS["upright_zoom"] = dict(VIEWS["upright"], z=ZOOM_Z)


def camera(run, zmid, view, width, height, azimuth=None, elevation=None):
    v = VIEWS[view]
    lo = np.array([run.x0, run.y0, zmid + v["z"][0]])
    hi = np.array([run.x1, run.y1, zmid + v["z"][1]])
    if "dir" in v:
        vd = np.asarray(v["dir"], float)
    else:
        vd = vr.direction(v["az"] if azimuth is None else azimuth,
                          v["el"] if elevation is None else elevation, v["up"])
    cam = vr.framed_view(lo, hi, vd, v["up"], v["fov"], width, height,
                         roll_deg=v["roll"], fill=v["fill"])
    return cam, lo, hi


# ----------------------------------------------------------------------------
# transfer functions
# ----------------------------------------------------------------------------
def _u(f, value, vmin=None, vmax=None):
    vmin = f.vmin if vmin is None else vmin
    vmax = f.vmax if vmax is None else vmax
    return (value - vmin) / (vmax - vmin)


def tf_T(theme, cold_alpha=0.88, shells=True, haze=1.0):
    f = vc.FIELD_T
    cm = vc.cmap(theme, "T")
    lg = math.log10
    isos = [(lg(2e4), cm(_u(f, lg(1.4e4))), cold_alpha)]
    if shells:
        isos += [(5.0, cm(_u(f, 5.0)), 0.22), (lg(4e5), cm(_u(f, lg(4e5))), 0.12)]
    sig = None
    if haze > 0:
        sig = vr.gaussian_bumps([_u(f, lg(4e4)), _u(f, lg(1.2e5)), _u(f, lg(3.5e5))],
                                [0.035, 0.035, 0.035],
                                [2.4 * haze, 1.6 * haze, 0.9 * haze])
    return vr.TransferFunction(f.vmin, f.vmax, cm, sig, isos)


def tf_P(theme, strength=1.0):
    f = vc.FIELD_P
    cm = vc.cmap(theme, "P")

    def sig(u):
        s = np.abs(2.0 * u - 1.0)                 # |stretched log p/p0| in [0, 1]
        return strength * 9.0 * np.clip((s - 0.28) / 0.72, 0, 1) ** 1.6
    return vr.TransferFunction(f.vmin, f.vmax, cm, sig, [])


def tf_tracer(theme, strength=1.0, iso=True):
    f = vc.FIELD_TR
    cm = vc.cmap(theme, "tracer")

    def sig(u):
        return strength * 2.6 * np.clip(np.sin(np.pi * np.clip(u, 0, 1)), 0, 1) ** 2 * (u > 0.04) * (u < 0.96)
    isos = [(0.5, cm(0.5), 0.30)] if iso else []
    return vr.TransferFunction(f.vmin, f.vmax, cm, sig, isos)


def tf_vx(theme, mach, strength=1.0, isos=True):
    """v_x / c_s,hot of a run of shear Mach `mach` (bulk speeds +-mach/2)."""
    f = vc.FIELD_VX
    cm = vc.cmap(theme, "vx")
    vb = 0.5 * mach

    def sig(u):
        v = vc.vx_unstretch(f.vmin + np.clip(u, 0, 1) * (f.vmax - f.vmin))
        x = np.clip(np.abs(v) / vb, 0.0, 1.0)
        return strength * 2.2 * np.sin(np.pi * x) ** 2
    sheets = []
    if isos:
        for v in (-0.5 * vb, 0.5 * vb):
            sv = float(vc.vx_stretch(v))
            sheets.append((sv, cm(_u(f, sv)), 0.28))
    return vr.TransferFunction(f.vmin, f.vmax, cm, sig, sheets)


def tf_edot(theme, erange, strength=1.0):
    vmin, vmax = erange
    cm = vc.cmap(theme, "edot")

    def sig(u):
        return strength * 16.0 * np.clip(u, 0, 1) ** 3
    return vr.TransferFunction(vmin, vmax, cm, sig, [])


def tf_glow(theme, erange, strength=1.0):
    """The emissivity's haze with the cold-gas surface (T = 2e4 K) inside it."""
    vmin, vmax = erange
    cm = vc.cmap(theme, "edot")
    surf = {"dark": (0.30, 0.42, 0.62, 1.0), "light": (0.55, 0.66, 0.82, 1.0)}[theme]

    def sig(u):
        return strength * 14.0 * np.clip(u, 0, 1) ** 2.5
    return vr.TransferFunction(vmin, vmax, cm, sig, [(math.log10(2e4), surf, 0.92)])


# ----------------------------------------------------------------------------
# a look = what to render with which tables
# ----------------------------------------------------------------------------
def scalars(d, erange):
    """The coloured scalars of the four fields of one window."""
    out = {}
    for key in vc.FIELD_ORDER:
        f = vc.FIELDS[key]
        if key == "edot":
            out[key] = f.scalar(d[key], floor=erange[0] - 1.0)
        else:
            out[key] = f.scalar(d[key])
    return out


# far walls: opacity, shading of the x / y / z faces, and how far the colours
# are lifted towards white (the light theme's walls are pastel, so the dark
# ends of the colour maps do not turn them muddy)
WALLS = {"dark": dict(alpha=0.80, shade=(0.78, 0.60, 0.92), lift=0.0),
         "light": dict(alpha=0.85, shade=(0.97, 0.90, 1.0), lift=0.6)}


# Phong terms of the surfaces: the light theme's need more ambient light, or
# their unlit sides turn slate-dark against the pale background
LIGHTING = {"dark": dict(ka=0.38, kd=0.72), "light": dict(ka=0.58, kd=0.55)}


# looks whose light-theme walls need another lift than WALLS gives (none now)
WALL_LIFT_LOOK = {}


def wall_cmap(theme, key, lift=None):
    cm = vc.cmap(theme, key)
    lift = WALLS[theme]["lift"] if lift is None else lift
    if lift <= 0:
        return cm

    def lifted(x):
        c = np.array(cm(x), dtype=np.float64)
        c[..., :3] = 1.0 - (1.0 - c[..., :3]) * (1.0 - lift)
        return c
    return lifted


def render_look(look, run, d, s, theme, cam, lo, hi, erange, ssaa=2, walls=True, step=0.4,
                wall_style=None, **extra):
    """Premultiplied RGBA of one look of one window (s: dict of scalars)."""
    origin = np.array([run.x0 + 0.5 * run.dx, run.y0 + 0.5 * run.dy, d["z"][0]])
    spacing = np.array([run.dx, run.dy, run.dz])
    kw = dict(LIGHTING[theme], ssaa=ssaa, step_voxels=step)
    kw.update(extra)
    wall_key = {"T": "T", "P": "P", "tracer": "tracer", "vx": "vx", "edot": "edot", "glow": "T"}[look]
    if walls:
        f = vc.FIELDS[wall_key]
        wr = erange if wall_key == "edot" else (f.vmin, f.vmax)
        ws = dict(WALLS[theme])
        if look in WALL_LIFT_LOOK.get(theme, {}):
            ws["lift"] = WALL_LIFT_LOOK[theme][look]
        ws.update(wall_style or {})
        kw.update(wall_vol=s[wall_key], wall_cmap=wall_cmap(theme, wall_key, ws["lift"]),
                  wall_range=wr, wall_alpha=ws["alpha"], wall_shade=ws["shade"])
    vol, iso_vol, tf, look_kw = look_spec(look, run, s, theme, erange)
    kw.update(look_kw)
    return vr.render(vol, origin, spacing, lo, hi, cam, tf, iso_vol=iso_vol, **kw)


def look_spec(look, run, s, theme, erange):
    """What a look renders: (scalar, scalar of its isosurfaces or None for the
    same, transfer function, its own render arguments).  The streamline
    tubes' visibility goes through the same (flowlines.look_visibility)."""
    if look == "T":
        return s["T"], None, tf_T(theme), dict(ks=0.32)
    if look == "P":
        return s["P"], None, tf_P(theme), {}
    if look == "tracer":
        return s["tracer"], None, tf_tracer(theme), {}
    if look == "vx":
        return s["vx"], None, tf_vx(theme, run.M), {}
    if look == "edot":
        return s["edot"], None, tf_edot(theme, erange), dict(gain=1.25 if theme == "dark" else 1.0)
    if look == "glow":
        return s["edot"], s["T"], tf_glow(theme, erange), dict(gain=1.35 if theme == "dark" else 1.0,
                                                               ks=0.45, shininess=40.0)
    raise ValueError(look)


LOOKS = ("T", "P", "tracer", "vx", "edot", "glow")


# ----------------------------------------------------------------------------
# outline and labels
# ----------------------------------------------------------------------------
def draw_outline(rgb, lo, hi, cam, theme, width=1.6, alpha=0.55, back=True):
    """The box's edges on an RGB float image (antialiased lines of `width` px)."""
    from matplotlib.colors import to_rgb
    front, hidden = vr.box_edges(lo, hi, cam)
    segs = front + (hidden if back else [])
    if not segs:
        return rgb
    col = np.array(to_rgb(vc.THEMES[theme]["box"]), np.float32)
    out = np.array(rgb, np.float32, copy=True)
    seg = np.array([[a[0], a[1], b[0], b[1]] for a, b in segs], np.float64)
    vr.draw_lines(out, seg, col, float(width), float(alpha))
    return out


def project_point(cam, p):
    px, depth = cam.project(np.asarray(p, float)[None])
    return px[0], depth[0]
