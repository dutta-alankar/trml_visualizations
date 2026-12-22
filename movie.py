#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Movies of the TRML runs: frames rendered at full resolution and stitched
into H.264 MP4s through ffmpeg (the binary that ships with imageio-ffmpeg).

Two kinds of 3D movie, made together from one pass over a run's (or a pair
of runs') dumps, both themes at once:

  solo_<field>   one field all through; the camera moves and zooms along a
                 smooth path while the simulation evolves (two frames per
                 dump interval, see movies3d), then looks around the last
                 snapshot;
  cycle_<field>  the same play with <field> as the primary field, but at key
                 times the evolution pauses: the frame cross-fades through the
                 other three fields, each with its own camera excursion that
                 leaves from the paused pose and returns to it, then back to
                 the primary field, and the evolution resumes.

Every camera pose is a function of a key, so a render is shared by every
movie that needs that (field, pose, dump, theme): the excursions of a field
are the same in every cycle movie that shows it, and the play renders of a
field serve its solo and its cycle movie.
"""

import math
import os
import subprocess

import numpy as np
from scipy.interpolate import PchipInterpolator

FPS = 30
# playback speed relative to the first version (a dump interval of 0.05 t_cc in
# two frames, 10 t_cc in 13 s): 0.5 = half as fast, every frame count doubled
SPEED = 0.5


def frames(n_at_full_speed):
    """A frame count of the first version at the playback SPEED."""
    return int(round(n_at_full_speed / SPEED))


# every movie opens on a title card (0.8 s) that turns into its first frame
# (0.5 s; the last frame of the turn is the first frame itself), whatever SPEED
CARD_S, TURN_S = 0.8, 0.5
N_CARD = int(round(CARD_S * FPS))
N_TURN = int(round(TURN_S * FPS))
N_OPEN = N_CARD + N_TURN - 1          # the frames before the first frame


# ----------------------------------------------------------------------------
# ffmpeg
# ----------------------------------------------------------------------------
class FFWriter:
    """Raw RGB frames -> H.264 MP4 (yuv420p, CRF 15 by default here, preset slow).  The file
    is written under a temporary name and moved into place on close()."""

    def __init__(self, path, width, height, fps=FPS, crf=15, preset="slow", threads=4):
        import imageio_ffmpeg
        self.path = path
        self.tmp = path + ".part.mp4"
        self.size = (width, height)
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        cmd = [imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error",
               "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{width}x{height}",
               "-r", str(fps), "-i", "-",
               "-c:v", "libx264", "-preset", preset, "-crf", str(crf),
               "-pix_fmt", "yuv420p", "-profile:v", "high", "-g", str(2 * fps),
               "-threads", str(threads), "-movflags", "+faststart", self.tmp]
        self.proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
        self.n = 0

    def write(self, rgb):
        a = np.asarray(rgb)
        if a.dtype != np.uint8:
            a = (np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)
        assert a.shape[1] == self.size[0] and a.shape[0] == self.size[1], a.shape
        self.proc.stdin.write(np.ascontiguousarray(a[..., :3]).tobytes())
        self.n += 1

    def close(self):
        self.proc.stdin.close()
        rc = self.proc.wait()
        if rc != 0:
            raise RuntimeError(f"ffmpeg failed ({rc}) for {self.path}")
        os.replace(self.tmp, self.path)
        return self.n


# ----------------------------------------------------------------------------
# camera choreography
# ----------------------------------------------------------------------------
# keyframes of the play, over the play's progress u in [0, 1]
PLAY_KEYS = {
    # the box lying across the frame (single runs)
    "hero": dict(u=[0.0, 0.22, 0.48, 0.74, 1.0],
                 az=[40.0, 18.0, -6.0, -28.0, -40.0],
                 el=[26.0, 13.0, 30.0, 17.0, 24.0],
                 zoom=[1.0, 1.22, 1.6, 1.3, 1.0]),
    # standing boxes side by side (pairs): a slow orbit about the vertical
    "upright": dict(u=[0.0, 0.25, 0.5, 0.75, 1.0],
                    az=[28.0, 62.0, 100.0, 136.0, 168.0],
                    el=[14.0, 6.0, 24.0, 10.0, 18.0],
                    zoom=[1.0, 1.18, 1.5, 1.25, 1.05]),
}

# each field's excursion from the paused pose: (d azimuth, d elevation, zoom
# factor), per view.  The lying box (hero) swings back towards broadside: an
# excursion that would take |azimuth| past HERO_AZ_MAX turns the other way
# (looking down the box's long axis puts its near end into the lens), and its
# zoom stays below HERO_ZOOM_MAX.
EXCURSIONS = {
    "hero": {"T": (30.0, 10.0, 1.3), "P": (-30.0, -8.0, 1.22),
             "tracer": (22.0, 16.0, 1.18), "vx": (-16.0, 18.0, 1.28), "edot": (-22.0, 6.0, 1.4)},
    "upright": {"T": (38.0, 10.0, 1.35), "P": (-38.0, -8.0, 1.25),
                "tracer": (24.0, 20.0, 1.15), "vx": (-20.0, 24.0, 1.3), "edot": (-24.0, 4.0, 1.6)},
}
HERO_AZ_MAX = 42.0
ZOOM_MAX = {"hero": 1.9, "upright": 2.0}


def base_view(view):
    """The camera path of a view: a zoom variant ('hero_zoom') moves as its base ('hero')."""
    return view[:-len("_zoom")] if view.endswith("_zoom") else view


def excursion_pose(view, field, az0, el0, z0, w):
    """The pose at weight w in [0, 1] of `field`'s excursion from (az0, el0, z0)."""
    view = base_view(view)
    daz, del_, zf = EXCURSIONS[view][field]
    if view == "hero" and abs(az0 + daz) > HERO_AZ_MAX:
        daz = -daz
    az = az0 + daz * w
    zm = z0 * (1.0 + (zf - 1.0) * w)
    if view in ZOOM_MAX:
        zm = min(zm, max(z0, ZOOM_MAX[view]))
    return az, el0 + del_ * w, zm, roll_for(view, az)

N_EXC = 38          # frames of one excursion (1.6 s)
N_FADE = 10         # frames of a cross-fade
N_HOLD_IN = 6       # frames held when the play pauses
N_HOLD_OUT = 4      # frames held before the play resumes
N_INTRO = 12        # frames held on the first dump
N_OUTRO = 24        # frames held at the very end


def roll_for(view, az):
    """The hero view tilts the box with the azimuth: a diagonal composition."""
    return -0.45 * az if base_view(view) == "hero" else 0.0


class Choreography:
    """Camera poses (azimuth, elevation, zoom, roll) of the play and of the
    excursions, as functions of a pose key."""

    def __init__(self, view, n_dumps):
        self.view = view = base_view(view)
        self.n = n_dumps
        k = PLAY_KEYS[view]
        self._f = {name: PchipInterpolator(k["u"], k[name]) for name in ("az", "el", "zoom")}

    def play(self, dump):
        u = dump / max(1, self.n - 1)
        az, el, zm = (float(self._f[n](u)) for n in ("az", "el", "zoom"))
        return az, el, zm, roll_for(self.view, az)

    def excursion(self, dump, field, k):
        az0, el0, z0, _ = self.play(dump)
        w = math.sin(math.pi * k / (N_EXC - 1)) ** 2          # 0 -> 1 -> 0, smooth ends
        return excursion_pose(self.view, field, az0, el0, z0, w)

    def pose(self, key):
        """key = ('play', dump) or ('exc', dump, field, k)."""
        if key[0] == "play":
            return self.play(key[1])
        return self.excursion(key[1], key[2], key[3])


# ----------------------------------------------------------------------------
# timelines: a frame is (dump, content); content is ('show', field, posekey)
# or ('fade', field_a, field_b, weight_b, posekey) (a fade keeps the camera still)
# ----------------------------------------------------------------------------
FIELDS = ("T", "P", "tracer", "vx", "edot")
PAUSE_TIMES_TCC = (2.0, 5.0, 10.0)


def pause_dumps(times_code, pause_tcc=PAUSE_TIMES_TCC, tcc=10.0):
    t = np.asarray(times_code)
    return [int(np.argmin(np.abs(t - p * tcc))) for p in pause_tcc]


def timeline_solo(field, n_dumps):
    fr = []
    last = n_dumps - 1
    fr += [(0, ("show", field, ("play", 0)))] * N_INTRO
    fr += [(d, ("show", field, ("play", d))) for d in range(n_dumps)]
    fr += [(last, ("show", field, ("exc", last, field, k))) for k in range(N_EXC)]
    fr += [(last, ("show", field, ("play", last)))] * (N_OUTRO // 2)
    return fr


def _pause(primary, d, final=False):
    fr = [(d, ("show", primary, ("play", d)))] * N_HOLD_IN
    cur = primary
    for f in FIELDS:
        if f == primary:
            continue
        for j in range(N_FADE):
            fr.append((d, ("fade", cur, f, (j + 1) / (N_FADE + 1), ("play", d))))
        fr += [(d, ("show", f, ("exc", d, f, k))) for k in range(N_EXC)]
        cur = f
    for j in range(N_FADE):
        fr.append((d, ("fade", cur, primary, (j + 1) / (N_FADE + 1), ("play", d))))
    fr += [(d, ("show", primary, ("play", d)))] * (N_OUTRO if final else N_HOLD_OUT)
    return fr


def timeline_cycle(primary, n_dumps, pauses):
    fr = [(0, ("show", primary, ("play", 0)))] * N_INTRO
    for d in range(n_dumps):
        fr.append((d, ("show", primary, ("play", d))))
        if d in pauses:
            fr += _pause(primary, d, final=(d == n_dumps - 1))
    return fr


def paused_flags(timeline):
    """True for the frames of a pause (the same dump shown more than once)."""
    out = []
    for i, (d, c) in enumerate(timeline):
        same = (i > 0 and timeline[i - 1][0] == d) or (i + 1 < len(timeline) and timeline[i + 1][0] == d)
        out.append(bool(same and d > 0))
    return out
