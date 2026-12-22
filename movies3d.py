#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""3D movies of one run (the box lying across the frame) or of two runs
side by side (the boxes standing, hot gas on top), in both themes.

  solo_<f>    field f throughout; the camera moves and zooms along a smooth
              path while the run evolves, then looks around the last snapshot
  cycle_<f>   f is the primary field; the play pauses at t = 2, 5 and 10 t_cc,
              cross-fades through the other fields (each with its own camera
              excursion from the paused pose and back), returns to f and
              resumes
  fields      (one run) the five fields at once, three panels over two, under
              one camera

Every movie opens on the title card (titlecard.py: the title and the
simulation parameters for 0.8 s, then 0.5 s into the first frame).  The
frame carries no title: the time alone at the top centre, long colour bars
along the bottom (panel labels over the boxes of a pair).

Frames: 1920 x 1080, 30 fps, at half the first version's pace (movie.SPEED):
four frames per dump interval, the in-between ones blending the renders of
the two dumps, each carried by the mean flow to that time (interp.states: no
invented mixed gas), H.264 CRF 15.  The box is held at the run's median z_mid
over the whole movie (it moves by < 0.1 L).
"""

import math
import os
import time

import numpy as np
import h5py
from PIL import Image, ImageDraw

import vis_common as vc
import styles
import compose
import interp
import movie as mv
import titlecard
import vr
import flowlines

FPS = mv.FPS
SUB = mv.frames(2)            # frames per dump interval in the play (4 at half speed)
W, H = 1920, 1080


# ----------------------------------------------------------------------------
# timelines on the fractional dump index tau = i + alpha
# ----------------------------------------------------------------------------
# frame counts at the playback speed (movie.SPEED): an excursion, a
# cross-fade, the holds when a pause begins and ends, the hold at the end
N_EXC = mv.frames(40)
N_FADE = mv.frames(10)
N_HOLD_IN = mv.frames(8)
N_HOLD_OUT = mv.frames(6)
N_OUTRO = mv.frames(36)
N_OPEN = mv.N_OPEN            # the title card and its turn into the first frame (1.3 s)


def play_taus(n, sub=SUB):
    taus = [i + j / sub for i in range(n - 1) for j in range(sub)]
    return taus + [float(n - 1)]


def opening(field):
    """The title card and its turn: ('open', field, posekey, k), all on the first frame."""
    return [(0.0, ("open", field, ("play", 0.0), k)) for k in range(N_OPEN)]


def timeline_solo(field, n):
    fr = opening(field)
    fr += [(t, ("show", field, ("play", t))) for t in play_taus(n)]
    last = float(n - 1)
    fr += [(last, ("show", field, ("exc", last, field, k))) for k in range(N_EXC)]
    fr += [(last, ("show", field, ("play", last)))] * (N_OUTRO // 2)
    return fr


def timeline_fields(n):
    """The five fields at once under one camera: the play and a last look around."""
    fr = opening("fields")
    fr += [(t, ("show", "fields", ("play", t))) for t in play_taus(n)]
    last = float(n - 1)
    fr += [(last, ("show", "fields", ("exc", last, "T", k))) for k in range(N_EXC)]
    fr += [(last, ("show", "fields", ("play", last)))] * (N_OUTRO // 2)
    return fr


def _pause(primary, tau, final):
    fr = [(tau, ("show", primary, ("play", tau)))] * N_HOLD_IN
    cur = primary
    for f in mv.FIELDS:
        if f == primary:
            continue
        for j in range(N_FADE):
            fr.append((tau, ("fade", cur, f, (j + 1) / (N_FADE + 1), ("play", tau))))
        fr += [(tau, ("show", f, ("exc", tau, f, k))) for k in range(N_EXC)]
        cur = f
    for j in range(N_FADE):
        fr.append((tau, ("fade", cur, primary, (j + 1) / (N_FADE + 1), ("play", tau))))
    fr += [(tau, ("show", primary, ("play", tau)))] * (N_OUTRO if final else N_HOLD_OUT)
    return fr


def timeline_cycle(primary, n, pauses):
    fr = opening(primary)
    for t in play_taus(n):
        fr.append((t, ("show", primary, ("play", t))))
        if t == int(t) and int(t) in pauses:
            fr += _pause(primary, t, final=(int(t) == n - 1))
    return fr


class Chor:
    """Camera poses on tau (see movie.Choreography; excursions of N_EXC frames)."""

    def __init__(self, view, n):
        self.c = mv.Choreography(view, n)
        self.view = mv.base_view(view)

    def pose(self, key):
        if key[0] == "play":
            return self.c.play(key[1])
        tau, field, k = key[1], key[2], key[3]
        az0, el0, z0, _ = self.c.play(tau)
        w = math.sin(math.pi * k / (N_EXC - 1)) ** 2          # 0 -> 1 -> 0, smooth ends
        return mv.excursion_pose(self.view, field, az0, el0, z0, w)


# ----------------------------------------------------------------------------
# data of one run over a fixed window
# ----------------------------------------------------------------------------
class Panel:
    def __init__(self, run, label, view, margin=0.12):
        self.run, self.label = run, label
        t, zm, zs = vc.zmid_track(run)
        self.times = t
        self.zbox = float(np.median(zm))
        v = styles.VIEWS[view]
        z = vc.z_centres(run)
        self.k0 = max(0, int(np.searchsorted(z, self.zbox + v["z"][0] - margin)) - 1)
        self.k1 = min(run.nz, int(np.searchsorted(z, self.zbox + v["z"][1] + margin)) + 1)
        self.z = z[self.k0:self.k1]
        self.files = run.dumps()
        self.erange = self._erange()
        # the velocity of the streamline tubes, block-averaged (flowlines)
        self.vf = flowlines.coarse_factor(run)
        self.vorigin, self.vspacing = flowlines.coarse_grid(run, self.k0, self.vf)

    def _erange(self):
        tops = []
        for fn in self.files[::40] + self.files[-1:]:
            with h5py.File(fn, "r") as f:
                e = vc._tsgroup(f)["vars"]["E_dot_cool"][self.k0:self.k1]
            tops.append(vc.edot_range(e.astype(np.float64) / self.run.dV_cm3)[1])
        top = max(tops)
        return (top - vc.EDOT_DECADES, top)

    def load(self, i):
        r = self.run
        with h5py.File(self.files[i], "r") as f:
            g = vc._tsgroup(f)
            t = float(g.attrs["time"])
            v = g["vars"]
            raw = {k: v[vc.FIELDS_RAW[k]][self.k0:self.k1] for k in mv.FIELDS}
            vy = v["VX2"][self.k0:self.k1]
            vz = v["VX3"][self.k0:self.k1]
        vx = raw["vx"]                                       # code units
        vel = np.stack([flowlines.coarsen(a, self.vf) for a in (vx, vy, vz)])
        del vy, vz
        raw["P"] = (raw["P"].astype(np.float64) * r.p_kb).astype(np.float32)
        raw["edot"] = (raw["edot"].astype(np.float64) / r.dV_cm3).astype(np.float32)
        raw["vx"] = (vx.astype(np.float64) * r.v_cs).astype(np.float32)
        s = {k: (vc.FIELDS[k].scalar(raw[k], floor=self.erange[0] - 1.0) if k == "edot"
                 else vc.FIELDS[k].scalar(raw[k])) for k in mv.FIELDS}
        s["vel"] = vel
        return dict(t=t, s=s, u=interp.plane_velocity(vx))

    def at(self, cache, tau):
        """(t, [(weight, scalars)]) at fractional dump index tau: one state at a
        dump, the two flow-shifted dumps in between (rendered separately and
        blended as images, see interp.states)."""
        i = int(math.floor(tau + 1e-9))
        a = tau - i
        A = cache[i]
        if a < 1e-6:
            return A["t"], [(1.0, A["s"])]
        B = cache[i + 1]
        dt = B["t"] - A["t"]
        u_cells = 0.5 * (A["u"] + B["u"]) * dt / self.run.dx
        sa = {k: interp.shift(A["s"][k], a * u_cells) for k in mv.FIELDS}
        sb = {k: interp.shift(B["s"][k], -(1.0 - a) * u_cells) for k in mv.FIELDS}
        uc = flowlines.coarse_shift(u_cells, self.vf)
        sa["vel"] = np.stack([interp.shift(A["s"]["vel"][c], a * uc) for c in range(3)])
        sb["vel"] = np.stack([interp.shift(B["s"]["vel"][c], -(1.0 - a) * uc) for c in range(3)])
        return A["t"] + a * dt, [(1.0 - a, sa), (a, sb)]


# ----------------------------------------------------------------------------
# the engine
# ----------------------------------------------------------------------------
class Movie3D:
    def __init__(self, runs, labels, outdir, prefix, card="", themes=("dark", "light"),
                 kinds=("solo", "cycle"), fields=mv.FIELDS, overwrite=False, n_dumps=None,
                 nsub=None, step=None, log=print, debug_every=0, debug_dir=None, zoom=False):
        # zoom: the box cut to (z - z_mid)/L in styles.ZOOM_Z, files *_zoom_<theme>.mp4
        self.zoom = zoom
        self.view = ("hero" if len(runs) == 1 else "upright") + ("_zoom" if zoom else "")
        self.panels = [Panel(r, lab, self.view) for r, lab in zip(runs, labels)]
        if len(self.panels) == 2:
            # one emissivity scale for both boxes (vis_common.common_erange):
            # a quantity has the same colour range in every box of a movie
            common = vc.common_erange([p.erange for p in self.panels])
            for p in self.panels:
                p.erange = common
        self.n = min(len(p.files) for p in self.panels)
        if n_dumps:
            self.n = min(self.n, n_dumps)
        self.times = self.panels[0].times[:self.n]
        self.pauses = mv.pause_dumps(self.times)
        self.chor = Chor(self.view, self.n)
        self.themes, self.log = themes, log
        coarse = max(p.run.N for p in self.panels) <= 80
        self.nsub = nsub or (2 if coarse else 1)          # rays per pixel
        self.step = step or (0.6 if coarse else 0.45)     # march step [cells]
        self.card = card                                  # the title card's parameters
        self.debug_every, self.debug_dir = debug_every, debug_dir
        self.streams = []
        self._bg = {}
        for theme in themes:
            zs = "_zoom" if zoom else ""
            if "fields" in kinds and len(runs) == 1:
                path = os.path.join(outdir, f"{prefix}_fields{zs}_{theme}.mp4")
                if overwrite or not vc.up_to_date(path, "movie"):
                    tl = timeline_fields(self.n)
                    self.streams.append(dict(theme=theme, kind="fields", field="fields", path=path, tl=tl,
                                             pos=0, paused=self._paused(tl)))
            for kind in kinds:
                if kind == "fields":
                    continue
                for f in fields:
                    path = os.path.join(outdir, f"{prefix}_{kind}_{f}{zs}_{theme}.mp4")
                    if vc.up_to_date(path, "movie") and not overwrite:
                        continue
                    tl = timeline_solo(f, self.n) if kind == "solo" else timeline_cycle(f, self.n, self.pauses)
                    self.streams.append(dict(theme=theme, kind=kind, field=f, path=path, tl=tl, pos=0,
                                             paused=self._paused(tl)))
        if len(self.panels) == 1:
            self.rects = [(0, 0, W, H)]
        else:
            self.rects = [(0, 0, W // 2, H), (W // 2, 0, W // 2, H)]
        self._lines = {}                                  # (panel, tau) -> traced streamlines

    @staticmethod
    def _paused(tl):
        out = []
        for k, (tau, c) in enumerate(tl):
            rep = (k > 0 and tl[k - 1][0] == tau) or (k + 1 < len(tl) and tl[k + 1][0] == tau)
            out.append(rep and tau > 0)
        return out

    # ---------------------------------------------------------------- layers
    def layer(self, theme, field, part):
        """The frame's furniture: 'static' (the panel labels of a pair; none
        for one box) or 'field' (the field's colour bar)."""
        if len(self.panels) == 1:
            if part == "static":
                return None
            p = self.panels[0]
            return compose.movie_layer_single(theme, field, p.erange if field == "edot" else None)
        if part == "static":
            field = "T"                          # (the static layer is the same for every field)
        return compose.movie_layer_pair(theme, field, tuple(p.label for p in self.panels),
                                        tuple(p.erange for p in self.panels), part=part)

    def background(self, theme):
        """The frame's background (each panel's gradient) and the band weights."""
        if theme not in self._bg:
            bg = np.zeros((H, W, 3), np.float32)
            for (x0, y0, w, h) in self.rects:
                bg[y0:y0 + h, x0:x0 + w] = vc.vr_background(theme, h, w)
            kind = "single" if len(self.panels) == 1 else "pair"
            self._bg[theme] = (bg, compose.band_alpha(H, **compose.MOVIE_BANDS[kind])[:, None, None])
        return self._bg[theme]

    # ---------------------------------------------------------------- render
    def _geom(self, field, posekey):
        """The boxes of a frame: [(panel, look, (x0, y0, w, h), cam, lo, hi,
        end labels?, (tube radius px, arrowhead scale))]."""
        pose = self.chor.pose(posekey)
        out = []
        if field == "fields":
            # the panels are small: the same camera path with a third of its zoom
            az, el, zoom, roll = pose
            pose = (az, el, 1.0 + 0.35 * (zoom - 1.0), roll)
            p = self.panels[0]
            pw, ph = compose.FIELD_PANEL
            for f, (x0, y0) in zip(mv.FIELDS, compose.FIELD_RECTS):
                cam, lo, hi = compose.pose_camera(p.run, p.zbox, self.view, pw, ph, *pose,
                                                  fill=0.76, offset=(0.0, 0.07))
                # small boxes: thinner tubes, smaller heads
                out.append((p, f, (x0, y0, pw, ph), cam, lo, hi, False, (1.7, 0.8)))
            return out
        if len(self.panels) == 1:
            fill, off, rpx = 0.86, (0.0, 0.03), (3.1, 1.0)
        else:
            # standing boxes, under the panel labels and over the colour bar
            # (a zoom box, 2.8 L against 2.5 L, comes out smaller: the
            # pairs have no zoom variant in the production)
            fill, off, rpx = 0.74, (0.0, 0.04), (2.7, 1.0)
        for p, (x0, y0, w, h) in zip(self.panels, self.rects):
            cam, lo, hi = compose.pose_camera(p.run, p.zbox, self.view, w, h, *pose, fill=fill, offset=off)
            out.append((p, field, (x0, y0, w, h), cam, lo, hi, True, rpx))
        return out

    def lines(self, p, tau, states):
        """The panel's streamlines at tau: traced on the blend of the states'
        (flow-carried) velocities, the same for every field, theme and camera."""
        key = (id(p), tau)
        if key not in self._lines:
            vel = sum(w * s["vel"] for w, s in states)
            v = styles.VIEWS[self.view]
            lo = np.array([p.run.x0, p.run.y0, p.zbox + v["z"][0]])
            hi = np.array([p.run.x1, p.run.y1, p.zbox + v["z"][1]])
            self._lines[key] = flowlines.trace_box(p.run, vel, p.vorigin, p.vspacing, p.zbox, lo, hi)
        return self._lines[key]

    def render(self, theme, field, posekey, tau, scal):
        """scal: id(panel) -> [(weight, scalars)].  The states are rendered and
        blended as images; on the blend go the streamline tubes (dimmed by
        each look's own volume in front of them), the box outlines and labels."""
        geom = self._geom(field, posekey)
        lists = list(scal.values())
        acc = None
        for q in range(len(lists[0])):
            w = lists[0][q][0]
            img = self._render(theme, field, geom, {pid: lst[q][1] for pid, lst in scal.items()})
            acc = img * w if acc is None else acc + img * w
        kind = "single" if len(self.panels) == 1 else "pair"
        for p, look, (x0, y0, w, h), cam, lo, hi, labels, (rpx, hsc) in geom:
            sub = acc[y0:y0 + h, x0:x0 + w]
            pts, ok = self.lines(p, tau, scal[id(p)])
            vis = flowlines.look_visibility(cam, lo, hi, scal[id(p)], p.run, p.z, look, theme, p.erange)
            sub = flowlines.draw_tubes(sub, cam, lo, hi, pts, ok, theme, vis, r_px=rpx, head_scale=hsc)
            sub = styles.draw_outline(sub, lo, hi, cam, theme, width=1.4 if w > 1000 else 1.1, alpha=0.5)
            if labels:
                b = compose.MOVIE_BANDS[kind]
                sub = compose.end_labels(sub, cam, lo, hi, theme, size=20,
                                         avoid=(b["top"][1] + 12, b["bottom"][1] + 12))
            acc[y0:y0 + h, x0:x0 + w] = sub
        return (np.clip(acc, 0, 1) * 255 + 0.5).astype(np.uint8)

    def _render(self, theme, field, geom, scal):
        """The rendered boxes of one state on their backgrounds (no decoration)."""
        frame = np.zeros((H, W, 3), np.float32)
        if field == "fields":
            pw, ph = compose.FIELD_PANEL
            corner = vc.vr_background(theme, ph, (W - 2 * pw) // 2)
            frame[ph:, :corner.shape[1]] = corner                 # the two empty corners
            frame[ph:, W - corner.shape[1]:] = corner
        for p, look, (x0, y0, w, h), cam, lo, hi, labels, (rpx, hsc) in geom:
            d = dict(z=p.z, zmid_box=p.zbox)
            img = styles.render_look(look, p.run, d, scal[id(p)], theme, cam, lo, hi, p.erange,
                                     ssaa=1, nsub=self.nsub, step=self.step)
            frame[y0:y0 + h, x0:x0 + w] = vr.over(img, vc.vr_background(theme, h, w))
        return frame

    # ---------------------------------------------------------------- frame furniture
    def time_tcc(self, tau):
        i = int(math.floor(tau + 1e-9))
        a = tau - i
        t = self.times[i] if a < 1e-6 else (1 - a) * self.times[i] + a * self.times[min(i + 1, self.n - 1)]
        return t / vc.TCC_CODE

    def furniture(self, img, theme, tau, paused, fields):
        """The slide on top of a rendered frame: the static layer, the field
        layer(s) (`fields` = [(field, opacity)]: during a cross-fade the old
        field's colour bar fades out before the new one fades in), the time at
        the top centre (with pause bars while paused) and the progress bar."""
        if fields[0][0] == "fields":
            return self.furniture_fields(img, theme, tau)
        bg, a = self.background(theme)
        out = img.astype(np.float32) / 255.0
        out = out * (1.0 - a) + bg * a                     # fade to the background under the text
        static = self.layer(theme, fields[0][0], "static")
        if static is not None:
            out = compose.apply_layer(out, static)
        for f, op in fields:
            if op > 0.0:
                out = compose.apply_layer(out, self.layer(theme, f, "field"), op)
        compose.blit_time_centre(out, W / 2, compose.TIME_Y, self.time_tcc(tau), theme, paused=paused)
        th = vc.THEMES[theme]
        frac = tau / max(1, self.n - 1)
        out[H - 4:H, :] = np.array(compose.rgb255(th["grid"]), np.float32) / 255.0
        out[H - 4:H, :int(W * frac)] = np.array(compose.rgb255(th["ink2"]), np.float32) / 255.0
        return (np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8)

    def background_fields(self, theme):
        """Each panel's background and the band that fades it back under the
        panel's colour bar (the two empty corners: background alone)."""
        key = ("fields", theme)
        if key not in self._bg:
            pw, ph = compose.FIELD_PANEL
            bg = np.zeros((H, W, 3), np.float32)
            a = np.zeros((H, W, 1), np.float32)
            corner = vc.vr_background(theme, ph, (W - 2 * pw) // 2)
            bg[ph:, :corner.shape[1]] = corner
            bg[ph:, W - corner.shape[1]:] = corner
            band = compose.band_alpha(ph, bottom=(92, 140))[:, None]
            for x0, y0 in compose.FIELD_RECTS:
                bg[y0:y0 + ph, x0:x0 + pw] = vc.vr_background(theme, ph, pw)
                a[y0:y0 + ph, x0:x0 + pw] = band[:, :, None] if band.ndim == 2 else band
            self._bg[key] = (bg, a)
        return self._bg[key]

    def furniture_fields(self, img, theme, tau):
        p = self.panels[0]
        bg, a = self.background_fields(theme)
        out = img.astype(np.float32) / 255.0
        out = out * (1.0 - a) + bg * a
        out = compose.apply_layer(out, compose.movie_layer_fields(theme, p.erange))
        compose.blit_time_centre(out, W / 2, compose.TIME_Y, self.time_tcc(tau), theme, size=36)
        th = vc.THEMES[theme]
        frac = tau / max(1, self.n - 1)
        out[H - 4:H, :] = np.array(compose.rgb255(th["grid"]), np.float32) / 255.0
        out[H - 4:H, :int(W * frac)] = np.array(compose.rgb255(th["ink2"]), np.float32) / 255.0
        return (np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8)

    # ---------------------------------------------------------------- run
    def run(self):
        if not self.streams:
            self.log("  nothing to do")
            return
        writers = {id(s): mv.FFWriter(s["path"], W, H, fps=FPS, crf=15) for s in self.streams}
        cache = {}
        t_start = time.time()
        n_render = 0
        for i in range(self.n):
            # the frames of every stream on [i, i+1)
            todo = []
            need_next = False
            for s in self.streams:
                tl = s["tl"]
                k = s["pos"]
                while k < len(tl) and tl[k][0] < i + 1 - 1e-9:
                    todo.append((s, k))
                    if tl[k][0] > i + 1e-9:
                        need_next = True
                    k += 1
            if not todo:
                continue
            # data: dump i (and i + 1 for in-between frames)
            for j in list(cache):
                if j < i:
                    del cache[j]
            self._lines = {k: v for k, v in self._lines.items() if k[1] >= i}
            for j in ([i, i + 1] if need_next else [i]):
                if j not in cache:
                    cache[j] = {id(p): p.load(j) for p in self.panels}
            # renders, shared by the streams
            renders = {}
            scal_at = {}
            for s, k in todo:
                tau, c = s["tl"][k]
                keys = [(s["theme"], c[1], c[2])] if c[0] in ("show", "open") else \
                    [(s["theme"], c[1], c[4]), (s["theme"], c[2], c[4])]
                for key in keys:
                    rk = key + (tau,)
                    if rk in renders:
                        continue
                    if tau not in scal_at:
                        scal_at[tau] = {}
                        for p in self.panels:
                            sub = {jj: cache[jj][id(p)] for jj in cache}
                            _, sc = p.at(sub, tau)
                            scal_at[tau][id(p)] = sc
                    renders[rk] = self.render(key[0], key[1], key[2], tau, scal_at[tau])
                    n_render += 1
            # write the frames
            for s, k in todo:
                tau, c = s["tl"][k]
                if c[0] == "open":
                    # the title card over the first frame, then the turn into it
                    if s.get("intro") is None:
                        first = self.furniture(renders[(s["theme"], c[1], c[2], tau)], s["theme"], tau, False,
                                               [(c[1], 1.0)])
                        s["intro"] = titlecard.Intro(first, s["theme"], self.card)
                    fr = s["intro"].frame(c[3])
                    if c[3] == N_OPEN - 1:
                        s["intro"] = None
                    writers[id(s)].write(fr)
                    s["pos"] = k + 1
                    continue
                if c[0] == "show":
                    img = renders[(s["theme"], c[1], c[2], tau)]
                    fields = [(c[1], 1.0)]
                else:
                    a = renders[(s["theme"], c[1], c[4], tau)].astype(np.float32)
                    b = renders[(s["theme"], c[2], c[4], tau)].astype(np.float32)
                    w = c[3]
                    w = w * w * (3 - 2 * w)                      # smoothstep fade
                    img = ((1 - w) * a + w * b + 0.5).astype(np.uint8)
                    fields = [(c[1], max(0.0, 1.0 - 2.0 * w)), (c[2], max(0.0, 2.0 * w - 1.0))]
                fr = self.furniture(img, s["theme"], tau, s["paused"][k], fields)
                writers[id(s)].write(fr)
                if self.debug_every and k % self.debug_every == 0:
                    os.makedirs(self.debug_dir, exist_ok=True)
                    Image.fromarray(fr).save(os.path.join(
                        self.debug_dir, f"{os.path.basename(s['path'])[:-4]}_{k:04d}.png"))
                s["pos"] = k + 1
            if i % 20 == 0 or i == self.n - 1:
                el = time.time() - t_start
                self.log(f"  dump {i:3d}/{self.n - 1}  renders {n_render}  {el / 60:.1f} min")
        for s in self.streams:
            nfr = writers[id(s)].close()
            self.log(f"  wrote {os.path.relpath(s['path'], vc.OUT)} ({nfr} frames, {nfr / FPS:.1f} s)")
