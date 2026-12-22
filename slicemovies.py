#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Slice movies: the x-z plane through the middle of the box (y = L/2)
animated over a whole run, dark and light theme in one pass.

  run movie      the five fields stacked as on the slice slide, z across,
                 (z - z_mid)/L in [-3.5, 3.5]:   runs/<group>/<tag>/slices_<theme>.mp4
  run zoom       the five fields side by side, z up (hot on top), over
                 (z - z_mid)/L in [-1.8, 1]:      runs/<group>/<tag>/slices_zoom_<theme>.mp4
On v_x / c_s,hot go the streamlines of the in-plane flow (flowlines): traced
every frame on the blend of the two dumps' velocities, each carried by the
mean flow as the images are, so they move smoothly; their arrowheads run
downstream.
  gallery movie  one field, a column per run (z up), for comparisons, over
                 [-2.5, 1.5] and (zoom) [-1.8, 1]:
                 compare/<group>/<set>/slices_<field>_<theme>.mp4, slices_<field>_zoom_<theme>.mp4

Every movie opens on the title card (titlecard.py: the title and the
simulation parameters for 0.8 s, then 0.5 s into the first frame); the frame
itself carries no title, only the time at the top centre.

Smooth and crisp: 1920 x 1080 at 30 fps, at half the first version's pace
(movie.SPEED): four frames per dump interval; an in-between frame blends the
colour-mapped slices of the two dumps, each carried to that time by the mean
flow (interp.states: each z row shifted along x by its plane-mean v_x, so the
sheared structure moves instead of cross-fading, and no mixed gas is
invented), H.264 CRF 15.  The slice window is held at the run's median z_mid
over the run (it moves by < 0.1 L), so the frame does not jitter.  Each
figure is drawn once; a frame redraws only the images, their labels and the
clock (matplotlib blitting).
"""

import math
import os
import time

import numpy as np
import h5py

import vis_common as vc
import interp
import movie as mv
import flowlines
import slices
import titlecard

FPS = mv.FPS
SUB = mv.frames(2)                  # frames per dump interval (4 at half speed)
N_OUTRO = mv.frames(36)             # frames held on the last dump
DPI = 160
SIZE = (12.0, 6.75)                 # inches: 1920 x 1080 at DPI
KEYS = vc.FIELD_ORDER
ZOOM_Z = (-1.8, 1.0)                # (z - z_mid)/L of the zoom variants
GALLERY_Z = (-2.5, 1.5)             # ... and of the full gallery movies
CLOCK_PT = 18                       # the clock's size (40 px)
CLOCK_Y = 1 - 48 / 1080             # its centre (figure fraction)


# ----------------------------------------------------------------------------
# data: one run's slice over a fixed window
# ----------------------------------------------------------------------------
class SliceSource:
    """The y = L/2 plane of a run over (z - z_box) in [-half, half], z_box the
    run's median z_mid; scalars per dump plus the plane-mean v_x."""

    def __init__(self, run, half=slices.HALF, margin=0.15, j=None):
        self.run = run
        t, zm, _ = vc.zmid_track(run)
        self.times = t
        self.zbox = float(np.median(zm))
        z = vc.z_centres(run)
        self.k0 = max(0, int(np.searchsorted(z, self.zbox - half - margin)) - 1)
        self.k1 = min(run.nz, int(np.searchsorted(z, self.zbox + half + margin)) + 1)
        self.z = z[self.k0:self.k1] - self.zbox
        self.j = run.ny // 2 if j is None else j
        self.jv = slice(0, run.ny, max(1, run.ny // 16))      # rows for the plane-mean v_x
        self.files = run.dumps()
        self.extent_zx = (self.z[0] - 0.5 * run.dz, self.z[-1] + 0.5 * run.dz, run.x0, run.x1)
        self.erange = self._erange()

    def _raw(self, i, fields=KEYS, vel=False):
        r = self.run
        with h5py.File(self.files[i], "r") as f:
            g = vc._tsgroup(f)
            t = float(g.attrs["time"])
            v = g["vars"]
            raw = {k: v[vc.FIELDS_RAW[k]][self.k0:self.k1, self.j, :] for k in fields}
            vx = v["VX1"][self.k0:self.k1, self.jv, :] if vel else None
            vz = v["VX3"][self.k0:self.k1, self.j, :] if vel else None
        if "P" in raw:
            raw["P"] = (raw["P"].astype(np.float64) * r.p_kb).astype(np.float32)
        if "edot" in raw:
            raw["edot"] = (raw["edot"].astype(np.float64) / r.dV_cm3).astype(np.float32)
        return t, raw, vx, vz

    def _erange(self):
        tops = []
        for i in list(range(0, len(self.files), 20)) + [len(self.files) - 1]:
            _, raw, _, _ = self._raw(i, fields=("edot",))
            tops.append(vc.edot_range(raw["edot"])[1])
        top = max(tops)
        return (top - vc.EDOT_DECADES, top)

    def load(self, i):
        t, raw, vx, vz = self._raw(i, vel=True)
        flow_x = np.asarray(raw["vx"], np.float32)                 # code units, for the streamlines
        raw["vx"] = (flow_x.astype(np.float64) * self.run.v_cs).astype(np.float32)
        s = {}
        for k in KEYS:
            f = vc.FIELDS[k]
            a = f.scalar(raw[k], floor=self.erange[0] - 1.0) if k == "edot" else f.scalar(raw[k])
            s[k] = np.ascontiguousarray(a[:, None, :], np.float32)       # [z, 1, x]
        s["_vx"] = np.ascontiguousarray(flow_x[:, None, :])
        s["_vz"] = np.ascontiguousarray(np.asarray(vz, np.float32)[:, None, :])
        return dict(t=t, s=s, u=vx.reshape(vx.shape[0], -1).mean(axis=1))

    def at(self, cache, tau):
        """(t, [(weight, {key: [z, x] scalars})]) at fractional dump index tau:
        one state at a dump, the two flow-shifted dumps in between (blended
        after colour mapping, see interp.states)."""
        i = int(math.floor(tau + 1e-9))
        a = tau - i
        A = cache[i]
        if a < 1e-6:
            return A["t"], [(1.0, {k: A["s"][k][:, 0, :] for k in A["s"]})]
        B = cache[i + 1]
        dt = B["t"] - A["t"]
        u_cells = 0.5 * (A["u"] + B["u"]) * dt / self.run.dx
        sa = {k: interp.shift(A["s"][k], a * u_cells)[:, 0, :] for k in A["s"]}
        sb = {k: interp.shift(B["s"][k], -(1.0 - a) * u_cells)[:, 0, :] for k in B["s"]}
        return A["t"] + a * dt, [(1.0 - a, sa), (a, sb)]


def colour(states, key, cm, vmin, vmax, transpose=False):
    """RGB of a field: each state colour-mapped, then blended with its weight."""
    rgb = None
    for w, s in states:
        a = s[key].T if transpose else s[key]
        c = cm((a - vmin) / (vmax - vmin))[..., :3]
        rgb = w * c if rgb is None else rgb + w * c
    return np.clip(rgb, 0.0, 1.0).astype(np.float32)


def plane_flow(states):
    """The in-plane flow (v_x, v_z) [2, z, x] of a frame: the states' blend."""
    return np.stack([sum(w * s["_vx"] for w, s in states), sum(w * s["_vz"] for w, s in states)])


def flow_z(extent_zx, nz, dz):
    """Plane centres (about z_mid) of a source's window."""
    return extent_zx[0] + (np.arange(nz) + 0.5) * dz


def play_taus(n, sub=SUB):
    return [i + j / sub for i in range(n - 1) for j in range(sub)] + [float(n - 1)]


def timeline(n):
    """The play, then a hold on the last dump (the title card comes before)."""
    return play_taus(n) + [float(n - 1)] * N_OUTRO


# ----------------------------------------------------------------------------
# figures drawn once, updated per frame
# ----------------------------------------------------------------------------
class _Blit:
    """Static figure + animated artists: frame() redraws only the animated ones."""

    def _finish(self):
        for a in self.animated:
            a.set_animated(True)
        self.fig.canvas.draw()
        self.bg = self.fig.canvas.copy_from_bbox(self.fig.bbox)

    def frame(self):
        c = self.fig.canvas
        c.restore_region(self.bg)
        for a in self.animated:
            a.axes.draw_artist(a) if a.axes is not None else self.fig.draw_artist(a)
        return np.asarray(c.buffer_rgba())[..., :3].copy()

    def close(self):
        import matplotlib.pyplot as plt
        plt.close(self.fig)


def _clock(t_tcc):
    return rf"$t = {t_tcc:.2f}\,t_\mathrm{{cc}}$"


def top_clock(fig, theme):
    """The clock alone at the top centre, laid out for t = 0.00 so that it does
    not shift as its digits change (it grows to the right from t = 10)."""
    th = vc.THEMES[theme]
    c = fig.text(0.5, CLOCK_Y, _clock(0.0), ha="center", va="center", fontsize=CLOCK_PT, color=th["ink"])
    fig.canvas.draw()
    x0 = c.get_window_extent(fig.canvas.get_renderer()).x0 / fig.bbox.width
    c.set_horizontalalignment("left")
    c.set_x(x0)
    return c


class Slide(_Blit):
    """The five fields as x-z strips (z across), as slices.slice_figure; the
    streamlines of the in-plane flow on v_x / c_s,hot."""

    def __init__(self, run, theme, erange, extent_zx, half=slices.HALF):
        plt = vc.setup_mpl(theme, base=11.0)
        th = vc.THEMES[theme]
        self.fig = fig = plt.figure(figsize=SIZE, dpi=DPI)
        W, H = SIZE
        top, bottom, gap = 0.66, 0.66, 0.17
        lab_w, cb_w = 0.45, 0.12 + 0.13 + 0.95
        strip_w = W - 0.6 - lab_w - cb_w
        strip_h = strip_w / (2 * half) * (run.x1 - run.x0)
        n = len(KEYS)
        avail = H - top - bottom
        if n * strip_h + (n - 1) * gap > avail:
            strip_h = (avail - (n - 1) * gap) / n
            strip_w = strip_h * (2 * half) / (run.x1 - run.x0)
        left = (W - (lab_w + strip_w + cb_w)) / 2 + lab_w
        y0 = bottom + (avail - (n * strip_h + (n - 1) * gap)) / 2
        self.ims, self.animated, self.maps = {}, [], {}
        axes = []
        for i, key in enumerate(KEYS):
            yb = y0 + (n - 1 - i) * (strip_h + gap)
            ax = fig.add_axes([left / W, yb / H, strip_w / W, strip_h / H])
            cax = fig.add_axes([(left + strip_w + 0.12) / W, yb / H, 0.13 / W, strip_h / H])
            vmin, vmax, _, _ = slices.field_norm(key, None, erange)
            im = ax.imshow(np.zeros((8, 8), np.float32), origin="lower", extent=extent_zx,
                           cmap=vc.cmap(theme, key), vmin=vmin, vmax=vmax, interpolation="auto",
                           aspect="equal", resample=True)
            slices.colorbar(fig, cax, im, key, theme, None, erange, labelsize=8.8, short=True)
            self.maps[key] = (vc.cmap(theme, key), vmin, vmax)
            ax.set_xlim(-half, half)
            ax.set_ylim(run.x0, run.x1)
            ax.set_yticks([0, 0.5, 1])
            ax.set_yticklabels(["0", "", "1"])
            ax.set_ylabel(r"$x/L$", labelpad=1)
            ax.tick_params(length=3, labelsize=9)
            if i < n - 1:
                ax.set_xticklabels([])
            for s in ax.spines.values():
                s.set_edgecolor(th["axis"])
                s.set_linewidth(0.6)
            lab = slices.pill(ax, vc.FIELDS[key].name, theme, x=0.006, y=0.92, size=10)
            self.ims[key] = im
            self.animated += [im]
            if key == "vx":
                self.flow = flowlines.PlaneLines(ax, theme)
                self.animated += self.flow.artists
            self.animated += [lab]
            axes.append(ax)
        axes[-1].set_xlabel(r"$(z - z_\mathrm{mid})\,/\,L$", labelpad=2)
        self.run, self.extent, self.zwin = run, extent_zx, (-half, half)
        self.clock = top_clock(fig, theme)
        # the progress of the run as a thin bar under the strips
        self.bar = fig.add_artist(plt.Line2D([left / W, left / W], [(y0 - 0.62) / H] * 2,
                                             color=th["ink2"], lw=2.0, solid_capstyle="butt"))
        self.bar_x = (left / W, (left + strip_w) / W)
        fig.add_artist(plt.Line2D(list(self.bar_x), [(y0 - 0.62) / H] * 2, color=th["grid"], lw=2.0,
                                  solid_capstyle="butt", zorder=0))
        self.animated += [self.clock, self.bar]
        self._finish()

    def update(self, states, t_tcc, frac):
        for k in KEYS:
            cm, vmin, vmax = self.maps[k]
            self.ims[k].set_data(colour(states, k, cm, vmin, vmax, transpose=True))   # rows x, columns z
        flow = plane_flow(states)
        z = flow_z(self.extent, flow.shape[1], self.run.dz)
        self.flow.set(flowlines.trace_plane(self.run, flow, z, self.zwin))
        self.clock.set_text(_clock(t_tcc))
        x0, x1 = self.bar_x
        self.bar.set_xdata([x0, x0 + frac * (x1 - x0)])


Slide4 = Slide          # (the old name)


class SlideZoom(_Blit):
    """The zoom of the slice slide: the five fields side by side as columns,
    z up (hot on top), over (z - z_mid)/L in zwin, each with its colour bar
    underneath; the streamlines of the in-plane flow on v_x / c_s,hot."""

    def __init__(self, run, theme, erange, extent_zx, zwin=ZOOM_Z):
        plt = vc.setup_mpl(theme, base=11.0)
        th = vc.THEMES[theme]
        self.fig = fig = plt.figure(figsize=SIZE, dpi=DPI)
        W, H = SIZE
        span = zwin[1] - zwin[0]
        n = len(KEYS)
        sep = 0.3                                        # between two columns [in]
        axl = 0.55                                       # the z axis left of the first column
        ch = 4.7                                         # column height [in]
        cw = ch * (run.x1 - run.x0) / span
        if axl + n * cw + (n - 1) * sep > W - 0.4:
            cw = (W - 0.4 - axl - (n - 1) * sep) / n
            ch = cw * span / (run.x1 - run.x0)
        tot = axl + n * cw + (n - 1) * sep
        left = (W - tot) / 2 + axl
        yb = 1.08                                        # the columns' bottom [in]
        z0, z1, xa, xb = extent_zx
        self.ims, self.maps, self.animated = {}, {}, []
        for i, key in enumerate(KEYS):
            x = left + i * (cw + sep)
            ax = fig.add_axes([x / W, yb / H, cw / W, ch / H])
            cax = fig.add_axes([x / W, (yb - 0.3) / H, cw / W, 0.085 / H])
            vmin, vmax, _, _ = slices.field_norm(key, None, erange)
            im = ax.imshow(np.zeros((8, 8), np.float32), origin="lower", extent=(xa, xb, z0, z1),
                           cmap=vc.cmap(theme, key), vmin=vmin, vmax=vmax, interpolation="auto",
                           aspect="equal", resample=True)
            slices.colorbar(fig, cax, im, key, theme, None, erange, orientation="horizontal", labelsize=8.5,
                            short=True)
            self.maps[key] = (vc.cmap(theme, key), vmin, vmax)
            ax.set_ylim(*zwin)
            ax.set_xlim(xa, xb)
            ax.set_xticks([])
            if i == 0:
                ax.set_yticks([v for v in (-1.5, -1.0, -0.5, 0.0, 0.5, 1.0) if zwin[0] <= v <= zwin[1]])
                ax.set_yticklabels([f"{v:g}" for v in ax.get_yticks()])
                ax.set_ylabel(r"$(z - z_\mathrm{mid})\,/\,L$", labelpad=3)
                ax.tick_params(length=3, labelsize=9.5)
            else:
                ax.set_yticks([])
            for s in ax.spines.values():
                s.set_edgecolor(th["axis"])
                s.set_linewidth(0.6)
            fig.text((x + cw / 2) / W, (yb + ch + 0.17) / H, vc.FIELDS[key].name, ha="center", va="center",
                     fontsize=12.5, fontweight="semibold", color=th["ink"])
            self.ims[key] = im
            self.animated.append(im)
            if key == "vx":
                self.flow = flowlines.PlaneLines(ax, theme, transpose=True)
                self.animated += self.flow.artists
        self.run, self.extent, self.zwin = run, extent_zx, zwin
        x_end = left + (n - 1) * (cw + sep) + cw
        self.clock = top_clock(fig, theme)
        ybar = 0.2
        self.bar = fig.add_artist(plt.Line2D([left / W, left / W], [ybar / H] * 2, color=th["ink2"], lw=2.0,
                                             solid_capstyle="butt"))
        self.bar_x = (left / W, x_end / W)
        fig.add_artist(plt.Line2D(list(self.bar_x), [ybar / H] * 2, color=th["grid"], lw=2.0,
                                  solid_capstyle="butt", zorder=0))
        self.animated += [self.clock, self.bar]
        self._finish()

    def update(self, states, t_tcc, frac):
        for k in KEYS:
            cm, vmin, vmax = self.maps[k]
            self.ims[k].set_data(colour(states, k, cm, vmin, vmax))       # rows z, columns x
        flow = plane_flow(states)
        z = flow_z(self.extent, flow.shape[1], self.run.dz)
        self.flow.set(flowlines.trace_plane(self.run, flow, z, self.zwin))
        self.clock.set_text(_clock(t_tcc))
        x0, x1 = self.bar_x
        self.bar.set_xdata([x0, x0 + frac * (x1 - x0)])


class Gallery(_Blit):
    """One field, a column per run: the x-z slice with z up (cold below)."""

    def __init__(self, runs, labels, key, theme, eranges, extents_zx, zwin=GALLERY_Z):
        plt = vc.setup_mpl(theme, base=11.0)
        th = vc.THEMES[theme]
        self.fig = fig = plt.figure(figsize=SIZE, dpi=DPI)
        self.key = key
        n = len(runs)
        top, bottom = 0.15, 0.13
        span = zwin[1] - zwin[0]
        W, H = 1920, 1080
        ch = 1 - top - bottom
        cw = ch * H / span / W
        gx = 0.012
        tot = n * cw + (n - 1) * gx
        if tot > 0.9:
            cw = (0.9 - (n - 1) * gx) / n
            ch = cw * W * span / H
            tot = 0.9
        x0 = 0.5 - tot / 2 + 0.01
        yb = bottom + (1 - top - bottom - ch) / 2
        self.clock = top_clock(fig, theme)
        self.ims, self.animated, self.maps, self.flows = [], [self.clock], [], []
        self.runs, self.extents, self.zwin = runs, extents_zx, zwin
        f = vc.FIELDS[key]
        # every run on one scale (the sets share it: vis_common.common_erange)
        same = key != "edot" or len({tuple(e) for e in eranges}) == 1
        for i, (r, lab) in enumerate(zip(runs, labels)):
            x = x0 + i * (cw + gx)
            ax = fig.add_axes([x, yb, cw, ch])
            vmin, vmax, _, _ = slices.field_norm(key, None, eranges[i] if key == "edot" else None)
            z0, z1, xa, xb = extents_zx[i]
            im = ax.imshow(np.zeros((8, 8), np.float32), origin="lower", extent=(xa, xb, z0, z1),
                           cmap=vc.cmap(theme, key), vmin=vmin, vmax=vmax, interpolation="auto",
                           aspect="equal", resample=True)
            ax.set_ylim(*zwin)
            ax.set_xlim(xa, xb)
            ax.set_xticks([])
            ax.set_yticks([])
            for s in ax.spines.values():
                s.set_edgecolor(th["axis"])
                s.set_linewidth(0.5)
            fig.text(x + cw / 2, yb + ch + 0.012, lab, ha="center", va="bottom", fontsize=11.5,
                     fontweight="semibold", color=th["ink"])
            if key == "edot" and not same:
                import compose
                compose.add_cbar(fig, [x + 0.08 * cw, yb - 0.058, 0.84 * cw, 0.011], key, theme,
                                 eranges[i], label="", fontsize=8, sparse=True)
            self.ims.append(im)
            self.maps.append((vc.cmap(theme, key), vmin, vmax))
            self.animated.append(im)
            if key == "vx":
                fl = flowlines.PlaneLines(ax, theme, transpose=True, scale=0.85)
                self.flows.append(fl)
                self.animated += fl.artists
        import compose
        if same:
            w = 0.42 if key == "edot" else 0.3
            compose.add_cbar(fig, [0.5 - w / 2, 0.035, w, 0.014], key, theme,
                             eranges[0] if key == "edot" else None, fontsize=10, max_ticks=9)
        else:
            fig.text(0.5, 0.008, f"{f.name}  {f.symbol} [{f.unit}]",
                     ha="center", va="bottom", fontsize=10, color=th["ink"])
        fig.text(x0 - 0.01, yb, "cold", ha="right", va="bottom", fontsize=10, color=th["ink2"])
        fig.text(x0 - 0.01, yb + ch, "hot", ha="right", va="top", fontsize=10, color=th["ink2"])
        fig.text(x0 - 0.01, yb + ch * (-zwin[0]) / span, r"$z_\mathrm{mid}$ $-$", ha="right", va="center",
                 fontsize=10, color=th["ink2"])
        self._finish()

    def update(self, states_per_run, t_tcc, frac=None):
        for im, (cm, vmin, vmax), states in zip(self.ims, self.maps, states_per_run):
            im.set_data(colour(states, self.key, cm, vmin, vmax))   # rows z, columns x
        for fl, r, ext, states in zip(self.flows, self.runs, self.extents, states_per_run):
            flow = plane_flow(states)
            fl.set(flowlines.trace_plane(r, flow, flow_z(ext, flow.shape[1], r.dz), self.zwin))
        self.clock.set_text(_clock(t_tcc))


# ----------------------------------------------------------------------------
# movies
# ----------------------------------------------------------------------------
def _play(sources, sinks, log=print, every=50):
    """Drive the timeline over the (common) dumps of `sources`; sinks get
    (k, t_tcc, [scalars per source], frac) per frame k."""
    n = min(len(s.files) for s in sources)
    tl = timeline(n)
    cache = {}
    t0 = time.time()
    for k, tau in enumerate(tl):
        i = int(math.floor(tau + 1e-9))
        need = [i] + ([i + 1] if tau - i > 1e-6 else [])
        for j in list(cache):
            if j < i:
                del cache[j]
        for j in need:
            if j not in cache:
                cache[j] = [s.load(j) for s in sources]
        vals = []
        t = None
        for q, s in enumerate(sources):
            sub = {jj: cache[jj][q] for jj in cache}
            tq, sc = s.at(sub, tau)
            t = tq if t is None else t
            vals.append(sc)
        for sink in sinks:
            sink(k, t / vc.TCC_CODE, vals, tau / max(1, n - 1))
        if log and k % (every * SUB) == 0:
            log(f"    frame {k}/{len(tl)}  {(time.time() - t0) / 60:.1f} min")
    return mv.N_OPEN + len(tl)


def _sink(fig, path, theme, card, update):
    """A sink writing `fig`'s frames to `path`, the title card first: update(vals,
    t, frac) brings the figure to a frame."""
    h, w = fig.frame().shape[:2]
    wr = mv.FFWriter(path, w, h, fps=FPS, crf=15)

    def sink(k, t, vals, frac):
        update(vals, t, frac)
        fr = fig.frame()
        if k == 0:
            intro = titlecard.Intro(fr, theme, card)
            for j in range(len(intro)):
                wr.write(intro.frame(j))
        wr.write(fr)
    return sink, (fig, wr)


def _close(closers):
    for fig, wr in closers:
        wr.close()
        fig.close()


def run_paths(run, themes=("dark", "light")):
    """{(variant, theme): path} of a run's slice movies (variant 'full' or 'zoom')."""
    return {(v, th): os.path.join(run.outdir, f"slices{'_zoom' if v == 'zoom' else ''}_{th}.mp4")
            for v in ("full", "zoom") for th in themes}


def run_movie(run, themes=("dark", "light"), overwrite=False, log=print):
    """runs/<group>/<tag>/slices_<theme>.mp4 and slices_zoom_<theme>.mp4, from one pass."""
    todo = [(v, th) for (v, th), p in run_paths(run, themes).items()
            if overwrite or not vc.up_to_date(p, "movie")]
    if not todo:
        return "skip"
    src = SliceSource(run)
    card = vc.run_card(run)
    sinks, closers = [], []
    for v, th in todo:
        fig = Slide(run, th, src.erange, src.extent_zx) if v == "full" else \
            SlideZoom(run, th, src.erange, src.extent_zx)
        sink, closer = _sink(fig, run_paths(run, themes)[(v, th)], th, card,
                             lambda vals, t, frac, fig=fig: fig.update(vals[0], t, frac))
        sinks.append(sink)
        closers.append(closer)
    nfr = _play([src], sinks, log=log)
    _close(closers)
    return f"{len(todo)} movies, {nfr} frames"


def gallery_path(outdir, key, variant, theme):
    return os.path.join(outdir, f"slices_{key}{'_zoom' if variant == 'zoom' else ''}_{theme}.mp4")


def gallery_movies(runs, labels, outdir, card, keys=KEYS, themes=("dark", "light"), overwrite=False,
                   log=print, variants=("full", "zoom")):
    """All fields' gallery movies of one set (full window and zoom) in one pass
    over the dumps; `card` is the title card's parameter line."""
    todo = [(k, v, th) for k in keys for v in variants for th in themes
            if overwrite or not vc.up_to_date(gallery_path(outdir, k, v, th), "movie")]
    if not todo:
        return "skip"
    srcs = [SliceSource(r) for r in runs]
    common = vc.common_erange([s.erange for s in srcs])      # one emissivity scale for the set
    for s in srcs:
        s.erange = common
    sinks, closers = [], []
    for k, v, th in todo:
        g = Gallery(runs, labels, k, th, [s.erange for s in srcs], [s.extent_zx for s in srcs],
                    zwin=ZOOM_Z if v == "zoom" else GALLERY_Z)
        sink, closer = _sink(g, gallery_path(outdir, k, v, th), th, card,
                             lambda vals, t, frac, g=g: g.update(vals, t))
        sinks.append(sink)
        closers.append(closer)
    nfr = _play(srcs, sinks, log=log)
    _close(closers)
    return f"{len(todo)} movies, {nfr} frames"


def gallery_movie(runs, labels, key, outdir, card, themes=("dark", "light"), overwrite=False, log=print):
    """One field's gallery movies of a set (see gallery_movies)."""
    return gallery_movies(runs, labels, outdir, card, keys=(key,), themes=themes, overwrite=overwrite, log=log)
