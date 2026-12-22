#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Streamlines of the velocity field: thin lines with arrowheads on the
slices of v_x / c_s,hot (the in-plane v_x, v_z), solid shaded tubes with
arrowheads in every 3D rendering (v_x, v_y, v_z).

A few lines, evenly spread and steady:
  * seeds on a fixed staggered lattice in the frame of the box, closer
    together near z_mid where the flow turns (slices: one every MID_DZ in z
    within MID_HALF of z_mid, x stepping through the box by the golden ratio,
    and one every SEED_DZ beyond, alternating between two x positions; 3D:
    the given number of points on each of the levels Z_LEVELS about z_mid),
    so in a movie a line changes only as the flow through its seed does;
  * each line is traced both ways from its seed along the direction field
    v/|v| (RK4, trilinear interpolation) for the same arc length LENGTH and
    stops where it leaves the box: slow regions do not bunch up, fast ones
    do not streak;
  * one arrowhead per line (ARROWS; more would sit at equal fractions of
    its length), at the middle of its length, pointing downstream.  It is
    drawn to be seen: an accent colour, larger than the line is wide, with a
    dark outline (slices) or a dark rim (3D).  A line shorter than MIN_HEAD
    head lengths has no head.
In a movie an in-between frame traces the blend of the two dumps'
velocities, each carried by the mean flow as the images are (interp), so
the lines move continuously from frame to frame.

The tubes are ray-cast impostors: each segment of a line is a cylinder and
each arrowhead a cone, intersected exactly per pixel (depth, normal), lit
with the renderings' own key light (Phong) and z-buffered against each
other.  Each is dimmed by the transmittance of the rendered volume between
it and the camera (the look's own transfer function and isosurfaces), so a
tube behind the cold-gas surface or the mixed-gas haze fades as it would
inside the gas.
"""

import math

import h5py
import numpy as np
from numba import njit, prange

import vis_common as vc
import vr

# ----------------------------------------------------------------------------
# how many lines, how long, how they look
# ----------------------------------------------------------------------------
LENGTH = 0.32               # arc length of a line on each side of its seed [L]
STEP = 0.008                # integration step [L]
SEED_DZ = 0.5               # slices: one seed every SEED_DZ along z away from the layer [L] ...
SEED_X = (0.3, 0.7)         # ... alternating between these x (fractions of the box);
MID_HALF = 0.55             # ... within MID_HALF of z_mid [L]
MID_DZ = 0.22               # ... one every MID_DZ, x stepping through the box by the golden ratio
# 3D: (level about z_mid [L], seeds on it); four of the seven levels within 0.3 L of z_mid
Z_LEVELS = ((-1.05, 3), (-0.5, 3), (-0.25, 3), (-0.05, 3), (0.15, 3), (0.4, 3), (0.85, 3))
# ... and for a long box ((z - z_mid)/L in [-3.5, 3.5]): two more seeds on each of
# six levels out in the bulk flows
Z_LEVELS_WIDE = ((-3.0, 2), (-2.3, 2), (-1.6, 2)) + Z_LEVELS + ((1.3, 2), (2.0, 2), (2.8, 2))
ARROWS = 1                  # arrowheads per line: at (k + 1/2) / ARROWS of its length
MIN_HEAD = 1.5              # no head on a line shorter than this many head lengths
COARSE_N = 64               # 3D: velocities block-averaged to about this many cells per L

# slices: light lines with a fine dark edge on the dark theme, the reverse on
# the light one (the colour maps of v_x are dark and light in the middle);
# arrowheads in an accent colour (gold, orange: neither end of the v_x maps,
# green and pink/magenta) with a dark outline
PLANE = {"dark": dict(color="#ffffff", edge="#000000", head="#ffbe2e", head_edge="#000000"),
         "light": dict(color="#161616", edge="#ffffff", head="#ec6a0c", head_edge="#161616")}
# head_px: arrowhead length [px]; head_w: its half-width and notch: the depth
# of the notch in its back, both in head lengths
PLANE_STYLE = dict(alpha=0.92, lw=0.8, edge_alpha=0.55, edge_lw=2.0, head_px=9.75, head_w=0.42, notch=0.3,
                   head_edge_lw=0.7, head_edge_alpha=0.9)
# 3D: tube, arrowhead and arrowhead-rim colours per theme; radius on screen (px
# at the box centre, for a 1920 x 1080 frame), arrowhead size in tube radii,
# shading (head_ka: the heads' brighter ambient), rim width [px]
TUBE = {"dark": dict(tube=(0.86, 0.88, 0.92), head=(1.0, 0.74, 0.20), rim=(0.02, 0.02, 0.02), ks=0.5),
        "light": dict(tube=(0.24, 0.25, 0.29), head=(0.93, 0.42, 0.05), rim=(0.07, 0.06, 0.05), ks=0.3)}
TUBE_STYLE = dict(r_px=3.1, head_r=2.55, head_len=6.75, taper=0.12, ka=0.34, kd=0.66, head_ka=0.55,
                  shininess=34.0, opacity=1.0, rim_px=1.7, rim_alpha=0.85)


# ----------------------------------------------------------------------------
# data
# ----------------------------------------------------------------------------
def read_plane(run, fn, k0, k1, j=None):
    """(v_x, v_z) [2, k1 - k0, nx] in the plane y index j (default: the
    middle, as the slices), code units."""
    j = run.ny // 2 if j is None else j
    with h5py.File(fn, "r") as h:
        v = vc._tsgroup(h)["vars"]
        return np.stack([v["VX1"][k0:k1, j, :], v["VX3"][k0:k1, j, :]]).astype(np.float32)


def coarse_factor(run):
    return max(1, int(run.N) // COARSE_N)


def coarsen(a, f):
    """Block mean of a [z, y, x] array over f^3 cells (each axis cut to a multiple of f)."""
    a = np.asarray(a, np.float32)
    if f == 1:
        return np.ascontiguousarray(a)
    nz, ny, nx = (s // f * f for s in a.shape)
    a = a[:nz, :ny, :nx]
    return np.ascontiguousarray(a.reshape(nz // f, f, ny // f, f, nx // f, f).mean(axis=(1, 3, 5),
                                                                                  dtype=np.float32))


def coarse_grid(run, k0, f):
    """World centre of coarse cell [0, 0, 0] and the coarse spacing, from plane k0."""
    z = vc.z_centres(run)
    origin = np.array([run.x0 + 0.5 * f * run.dx, run.y0 + 0.5 * f * run.dy, z[k0] + 0.5 * (f - 1) * run.dz])
    return origin, np.array([run.dx, run.dy, run.dz]) * f


def coarse_shift(u_cells, f):
    """Per-plane mean-flow shifts in cells (interp) on the coarse grid."""
    u = np.asarray(u_cells, np.float64)
    if f == 1:
        return u
    n = len(u) // f
    return u[:n * f].reshape(n, f).mean(axis=1) / f


def box_planes(run, lo, hi):
    """The planes k0:k1 that hold the box [lo, hi] and a coarse cell more."""
    f = coarse_factor(run)
    k0 = max(0, int(math.floor((lo[2] - run.z0) / run.dz)) - 2 * f)
    k1 = min(run.nz, int(math.ceil((hi[2] - run.z0) / run.dz)) + 2 * f)
    return k0, k1


def read_volume(run, fn, k0, k1, vx=None):
    """The velocity of planes k0:k1 block-averaged to ~COARSE_N cells per L:
    ([3, z, y, x] code units, origin, spacing).  vx: VX1 of those planes if
    it has been read already."""
    f = coarse_factor(run)
    with h5py.File(fn, "r") as h:
        v = vc._tsgroup(h)["vars"]
        comps = [coarsen(v["VX1"][k0:k1] if vx is None else vx, f),
                 coarsen(v["VX2"][k0:k1], f), coarsen(v["VX3"][k0:k1], f)]
    o, sp = coarse_grid(run, k0, f)
    return np.ascontiguousarray(np.stack(comps)), o, sp


# ----------------------------------------------------------------------------
# seeds
# ----------------------------------------------------------------------------
def plane_seeds(run, zwin, dz=SEED_DZ):
    """(z, x) seeds of a slice over zwin (z about z_mid): one every ~MID_DZ
    within MID_HALF of z_mid, x stepping through the box by the golden ratio
    (a low-discrepancy sequence); beyond, one every ~dz, alternating between
    the two x of SEED_X, counted outwards from the band."""
    a, b = max(zwin[0], -MID_HALF), min(zwin[1], MID_HALF)
    zs, xs = [], []
    if b > a:
        m = max(1, int(round((b - a) / MID_DZ)))
        for i in range(m):
            zs.append(a + (i + 0.5) * (b - a) / m)
            xs.append(0.15 + 0.7 * ((0.5 + 0.6180339887498949 * (i + 1)) % 1.0))
    for z0, z1, side in ((zwin[0], min(a, zwin[1]), -1), (max(b, zwin[0]), zwin[1], 1)):
        if z1 - z0 < 0.5 * dz:
            continue
        n = max(1, int(round((z1 - z0) / dz)))
        st = (z1 - z0) / n
        for i in range(n):
            zs.append(z1 - (i + 0.5) * st if side < 0 else z0 + (i + 0.5) * st)
            xs.append(SEED_X[i % 2])
    x = run.x0 + np.array(xs) * (run.x1 - run.x0)
    return np.stack([np.array(zs, np.float64), x], axis=1)


def box_seeds(run, zc, levels=Z_LEVELS):
    """World seeds (x, y, z) of the 3D lines about z_mid = zc: on each level
    (z, n) the next n points of a low-discrepancy (R2) sequence, kept off the
    x faces (the bulk flow runs along x)."""
    pts, k = [], 0
    for lev, per in levels:
        for _ in range(per):
            k += 1
            u = (0.5 + 0.7548776662466927 * k) % 1.0
            w = (0.5 + 0.5698402909980532 * k) % 1.0
            pts.append((run.x0 + (0.3 + 0.4 * u) * (run.x1 - run.x0),
                        run.y0 + (0.12 + 0.76 * w) * (run.y1 - run.y0), zc + lev))
    return np.array(pts, np.float64)


# ----------------------------------------------------------------------------
# tracing
# ----------------------------------------------------------------------------
@njit(cache=True, fastmath=True)
def _dir(vel, ox, oy, oz, hx, hy, hz, per_x, per_y, x, y, z):
    fx = (x - ox) / hx
    fy = (y - oy) / hy
    fz = (z - oz) / hz
    u = vr._trilinear(vel[0], fx, fy, fz, per_x, per_y)
    v = vr._trilinear(vel[1], fx, fy, fz, per_x, per_y)
    w = vr._trilinear(vel[2], fx, fy, fz, per_x, per_y)
    n = math.sqrt(u * u + v * v + w * w)
    if n < 1e-30:
        return 0.0, 0.0, 0.0, False
    return u / n, v / n, w / n, True


@njit(cache=True, fastmath=True)
def _trace(vel, org, sp, per_x, per_y, lo, hi, seeds, ds, nsteps, out, ok):
    ox, oy, oz = org[0], org[1], org[2]
    hx, hy, hz = sp[0], sp[1], sp[2]
    for s in range(seeds.shape[0]):
        x0, y0, z0 = seeds[s, 0], seeds[s, 1], seeds[s, 2]
        if x0 < lo[0] or x0 > hi[0] or y0 < lo[1] or y0 > hi[1] or z0 < lo[2] or z0 > hi[2]:
            continue
        out[s, nsteps, 0] = x0
        out[s, nsteps, 1] = y0
        out[s, nsteps, 2] = z0
        ok[s, nsteps] = 1
        for half in range(2):
            hh = -ds if half == 0 else ds
            x, y, z = x0, y0, z0
            for k in range(1, nsteps + 1):
                ax, ay, az, g1 = _dir(vel, ox, oy, oz, hx, hy, hz, per_x, per_y, x, y, z)
                if not g1:
                    break
                bx, by, bz, g2 = _dir(vel, ox, oy, oz, hx, hy, hz, per_x, per_y,
                                      x + 0.5 * hh * ax, y + 0.5 * hh * ay, z + 0.5 * hh * az)
                cx, cy, cz, g3 = _dir(vel, ox, oy, oz, hx, hy, hz, per_x, per_y,
                                      x + 0.5 * hh * bx, y + 0.5 * hh * by, z + 0.5 * hh * bz)
                dx, dy, dz, g4 = _dir(vel, ox, oy, oz, hx, hy, hz, per_x, per_y,
                                      x + hh * cx, y + hh * cy, z + hh * cz)
                if not (g2 and g3 and g4):
                    break
                x += hh * (ax + 2.0 * bx + 2.0 * cx + dx) / 6.0
                y += hh * (ay + 2.0 * by + 2.0 * cy + dy) / 6.0
                z += hh * (az + 2.0 * bz + 2.0 * cz + dz) / 6.0
                if x < lo[0] or x > hi[0] or y < lo[1] or y > hi[1] or z < lo[2] or z > hi[2]:
                    break
                i = nsteps + k if half == 1 else nsteps - k
                out[s, i, 0] = x
                out[s, i, 1] = y
                out[s, i, 2] = z
                ok[s, i] = 1


def trace(vel, origin, spacing, lo, hi, seeds, length, ds, periodic=(True, True)):
    """Streamlines of vel [3, z, y, x] (cell [0,0,0] centred on `origin`)
    through `seeds` (n, 3), each LENGTH both ways, inside the box [lo, hi]:
    (points [n, 2 m + 1, 3], valid [n, 2 m + 1]); the seed is at index m."""
    nsteps = max(1, int(round(length / ds)))
    n = len(seeds)
    out = np.zeros((n, 2 * nsteps + 1, 3), np.float64)
    ok = np.zeros((n, 2 * nsteps + 1), np.uint8)
    _trace(np.ascontiguousarray(vel, np.float32), np.asarray(origin, np.float64), np.asarray(spacing, np.float64),
           bool(periodic[0]), bool(periodic[1]), np.asarray(lo, np.float64), np.asarray(hi, np.float64),
           np.ascontiguousarray(seeds, np.float64), float(ds), nsteps, out, ok)
    return out, ok.astype(bool)


def trace_plane(run, vxz, z, zwin, seeds=None):
    """In-plane streamlines of vxz [2, nz, nx] = (v_x, v_z) on the plane
    centres z (about z_mid) over zwin: [n, m, 2] of (z, x), NaN where a line
    stopped, the seed in the middle."""
    vel = np.zeros((3, vxz.shape[1], 1, vxz.shape[2]), np.float32)
    vel[0, :, 0, :] = vxz[0]
    vel[2, :, 0, :] = vxz[1]
    seeds = plane_seeds(run, zwin) if seeds is None else seeds
    s3 = np.stack([seeds[:, 1], np.zeros(len(seeds)), seeds[:, 0]], axis=1)
    L = run.x1 - run.x0
    pts, ok = trace(vel, (run.x0 + 0.5 * run.dx, 0.0, z[0]), (run.dx, 1.0, z[1] - z[0]),
                    (run.x0, -1.0, zwin[0]), (run.x1, 1.0, zwin[1]), s3, LENGTH * L, STEP * L)
    return np.where(ok[..., None], pts[..., [2, 0]], np.nan)


def trace_box(run, vel, origin, spacing, zc, lo, hi, levels=Z_LEVELS):
    """The 3D lines of a box about z_mid = zc: (points, valid)."""
    L = run.x1 - run.x0
    return trace(vel, origin, spacing, lo, hi, box_seeds(run, zc, levels), LENGTH * L, STEP * L)


def _run_about_seed(ok):
    """First and last index of the valid points around the seed (the middle)."""
    c = len(ok) // 2
    if not ok[c]:
        return None
    i0, i1 = c, c
    while i0 > 0 and ok[i0 - 1]:
        i0 -= 1
    while i1 < len(ok) - 1 and ok[i1 + 1]:
        i1 += 1
    return (i0, i1) if i1 - i0 >= 2 else None


def arrow_marks(P, head, n=ARROWS):
    """Points and unit tangents along the polyline P [k, d] at the fractions
    (j + 1/2) / n of its length (n = 1: its middle); none if the line is
    shorter than MIN_HEAD heads of length `head`."""
    seg = np.linalg.norm(np.diff(P, axis=0), axis=1)
    s = np.concatenate([[0.0], np.cumsum(seg)])
    if s[-1] < MIN_HEAD * head or n < 1:
        return np.zeros((0, P.shape[1])), np.zeros((0, P.shape[1]))
    sm = s[-1] * (np.arange(n) + 0.5) / n
    h = 0.3 * head                       # the tangent: the chord over a head's length
    a = np.stack([np.interp(sm - h, s, P[:, i]) for i in range(P.shape[1])], axis=1)
    b = np.stack([np.interp(sm + h, s, P[:, i]) for i in range(P.shape[1])], axis=1)
    p = np.stack([np.interp(sm, s, P[:, i]) for i in range(P.shape[1])], axis=1)
    t = b - a
    t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-12)
    return p, t


# ----------------------------------------------------------------------------
# slices: lines and arrowheads as matplotlib collections
# ----------------------------------------------------------------------------
class PlaneLines:
    """The streamlines of one slice axes.  transpose: the axes show z up and x
    across (else z across, x up).  set() replaces the lines, so a movie
    frame only resets the data of the two collections."""

    def __init__(self, ax, theme, transpose=False, zorder=4, scale=1.0):
        from matplotlib.collections import LineCollection, PolyCollection
        import matplotlib.patheffects as pe
        from matplotlib.colors import to_rgba
        st, c = PLANE_STYLE, PLANE[theme]
        self.transpose = transpose
        self.lines = LineCollection([], colors=[to_rgba(c["color"], st["alpha"])], linewidths=st["lw"] * scale,
                                    capstyle="round", joinstyle="round", zorder=zorder)
        self.lines.set_path_effects([pe.Stroke(linewidth=st["edge_lw"] * scale,
                                               foreground=to_rgba(c["edge"], st["edge_alpha"])), pe.Normal()])
        self.heads = PolyCollection([], facecolors=[to_rgba(c["head"], 1.0)],
                                    edgecolors=[to_rgba(c["head_edge"], st["head_edge_alpha"])],
                                    linewidths=st["head_edge_lw"] * scale, joinstyle="miter",
                                    zorder=zorder + 0.1)
        ax.add_collection(self.lines)
        ax.add_collection(self.heads)
        ax.apply_aspect()
        bb = ax.get_window_extent()
        xl = ax.get_xlim()
        self.head = st["head_px"] * scale / (bb.width / abs(xl[1] - xl[0]))      # in data units
        self.artists = [self.lines, self.heads]

    def set(self, lines):
        """lines [n, m, 2] of (z, x) (trace_plane)."""
        segs, tris = [], []
        a = self.head
        for line in lines:
            ok = ~np.isnan(line[:, 0])
            r = _run_about_seed(ok)
            if r is None:
                continue
            P = line[r[0]:r[1] + 1]
            P = P[:, ::-1] if self.transpose else P           # plot coordinates
            segs.append(P)
            pts, tan = arrow_marks(P, a)
            hw, nt = PLANE_STYLE["head_w"] * a, PLANE_STYLE["notch"] * a
            for p, t in zip(pts, tan):
                n = np.array([-t[1], t[0]])
                tip, base = p + 0.55 * a * t, p - 0.45 * a * t
                # a barbed head: tip, one barb, the notch in its back, the other barb
                tris.append(np.array([tip, base + hw * n, base + nt * t, base - hw * n]))
        self.lines.set_segments(segs)
        self.heads.set_verts(tris)


def plane_lines(ax, theme, run, vxz, z, zwin, transpose=False, scale=1.0):
    """A slice's streamlines drawn once (stills)."""
    pl = PlaneLines(ax, theme, transpose=transpose, scale=scale)
    pl.set(trace_plane(run, vxz, z, zwin))
    return pl


# ----------------------------------------------------------------------------
# 3D: how much of the rendered volume lies between the camera and a point
# ----------------------------------------------------------------------------
@njit(parallel=True, cache=True, fastmath=True)
def _transmit(pts, cam, vol, iso_vol, org, sp, per_x, per_y, lo, hi, lut_sigma, s_min, inv_ds,
              iso_vals, iso_alpha, step, out):
    n = pts.shape[0]
    nl = lut_sigma.shape[0]
    n_iso = iso_vals.shape[0]
    for i in prange(n):
        dx = pts[i, 0] - cam[0]
        dy = pts[i, 1] - cam[1]
        dz = pts[i, 2] - cam[2]
        dist = math.sqrt(dx * dx + dy * dy + dz * dz)
        if dist <= 0.0:
            out[i] = 1.0
            continue
        dx /= dist
        dy /= dist
        dz /= dist
        t0 = 0.0
        for a in range(3):
            d = dx if a == 0 else (dy if a == 1 else dz)
            if abs(d) > 1e-12:
                ta = (lo[a] - cam[a]) / d
                tb = (hi[a] - cam[a]) / d
                if ta > tb:
                    tmp = ta
                    ta = tb
                    tb = tmp
                if ta > t0:
                    t0 = ta
        T = 1.0
        t = t0
        sp_iso = 0.0
        first = True
        while t < dist and T > 1e-3:
            x = cam[0] + dx * t
            y = cam[1] + dy * t
            z = cam[2] + dz * t
            fx = (x - org[0]) / sp[0]
            fy = (y - org[1]) / sp[1]
            fz = (z - org[2]) / sp[2]
            if nl > 1:
                s = vr._trilinear(vol, fx, fy, fz, per_x, per_y)
                u = (s - s_min) * inv_ds * (nl - 1)
                if u < 0.0:
                    u = 0.0
                if u > nl - 1.0001:
                    u = nl - 1.0001
                i0 = int(u)
                w = u - i0
                sig = lut_sigma[i0] * (1.0 - w) + lut_sigma[i0 + 1] * w
                if sig > 0.0:
                    T *= math.exp(-sig * step)
            if n_iso > 0:
                si = vr._trilinear(iso_vol, fx, fy, fz, per_x, per_y)
                if not first:
                    for k in range(n_iso):
                        v = iso_vals[k]
                        if (sp_iso - v) * (si - v) < 0.0:
                            T *= 1.0 - iso_alpha[k]
                sp_iso = si
            first = False
            t += step
        out[i] = T


def transmittance(pts, cam, lo, hi, vol, iso_vol, tf, origin, spacing):
    """Transmittance [n] of the rendered volume (vol through tf, isosurfaces of
    tf on iso_vol) from the camera to each of the points (n, 3)."""
    p = np.ascontiguousarray(np.asarray(pts, np.float64).reshape(-1, 3))
    out = np.ones(len(p), np.float64)
    if len(p) == 0:
        return out
    step = 0.75 * float(np.min(spacing))
    _transmit(p, np.asarray(cam.pos, np.float64), np.ascontiguousarray(vol, np.float32),
              np.ascontiguousarray(vol if iso_vol is None else iso_vol, np.float32),
              np.asarray(origin, np.float64), np.asarray(spacing, np.float64), True, True,
              np.asarray(lo, np.float64), np.asarray(hi, np.float64), tf.sigma, float(tf.s_min),
              1.0 / (tf.s_max - tf.s_min), tf.iso_vals, tf.iso_alpha, step, out)
    return out


# ----------------------------------------------------------------------------
# 3D: tubes and cones, ray-cast per pixel
# ----------------------------------------------------------------------------
@njit(cache=True, fastmath=True)
def _prims(zb, cb, ab, hb, cam_pos, fwd, right, up, tan_half, aspect, W, H, prims, alpha, cols, amb, hflag,
           lx, ly, lz, kd, ks, shin):
    """Each primitive (P0, P1, r0, r1): a cylinder (r0 = r1) or a cone frustum
    along P0 -> P1, front surface only; the nearest one wins a pixel.  amb:
    each one's ambient light; hb records the winner's hflag per pixel."""
    ox, oy, oz = cam_pos[0], cam_pos[1], cam_pos[2]
    for p in range(prims.shape[0]):
        x0, y0, z0 = prims[p, 0], prims[p, 1], prims[p, 2]
        x1, y1, z1 = prims[p, 3], prims[p, 4], prims[p, 5]
        r0, r1 = prims[p, 6], prims[p, 7]
        axx, axy, axz = x1 - x0, y1 - y0, z1 - z0
        ln = math.sqrt(axx * axx + axy * axy + axz * axz)
        if ln < 1e-12 or alpha[p] <= 0.0:
            continue
        axx /= ln
        axy /= ln
        axz /= ln
        # the primitive's pixel box from its projected ends
        cmn, cmx, rmn, rmx = 1e30, -1e30, 1e30, -1e30
        dmin = 1e30
        ok = True
        for e in range(2):
            px = x0 if e == 0 else x1
            py = y0 if e == 0 else y1
            pz = z0 if e == 0 else z1
            vx_, vy_, vz_ = px - ox, py - oy, pz - oz
            zc = vx_ * fwd[0] + vy_ * fwd[1] + vz_ * fwd[2]
            if zc <= 1e-6:
                ok = False
                break
            xc = vx_ * right[0] + vy_ * right[1] + vz_ * right[2]
            yc = vx_ * up[0] + vy_ * up[1] + vz_ * up[2]
            col = (xc / (zc * tan_half * aspect) + 1.0) * 0.5 * W - 0.5
            row = (1.0 - yc / (zc * tan_half)) * 0.5 * H - 0.5
            cmn = min(cmn, col)
            cmx = max(cmx, col)
            rmn = min(rmn, row)
            rmx = max(rmx, row)
            dmin = min(dmin, zc)
        if not ok:
            continue
        pad = max(r0, r1) / (dmin * 2.0 * tan_half / H) + 2.0
        c_lo = max(0, int(cmn - pad))
        c_hi = min(W - 1, int(cmx + pad) + 1)
        r_lo = max(0, int(rmn - pad))
        r_hi = min(H - 1, int(rmx + pad) + 1)
        if c_hi < c_lo or r_hi < r_lo:
            continue
        # cone: normals lean towards the narrow end
        dr = r0 - r1
        sl = math.sqrt(ln * ln + dr * dr)
        cphi, sphi = ln / sl, dr / sl
        w0x, w0y, w0z = ox - x0, oy - y0, oz - z0
        e_ = axx * w0x + axy * w0y + axz * w0z
        for r in range(r_lo, r_hi + 1):
            sy = (1.0 - (r + 0.5) / H * 2.0) * tan_half
            for c in range(c_lo, c_hi + 1):
                sx = ((c + 0.5) / W * 2.0 - 1.0) * tan_half * aspect
                dx = fwd[0] + sx * right[0] + sy * up[0]
                dy = fwd[1] + sx * right[1] + sy * up[1]
                dz = fwd[2] + sx * right[2] + sy * up[2]
                nr = math.sqrt(dx * dx + dy * dy + dz * dz)
                dx /= nr
                dy /= nr
                dz /= nr
                # closest approach of the ray and the axis
                b = dx * axx + dy * axy + dz * axz
                dd = dx * w0x + dy * w0y + dz * w0z
                den = 1.0 - b * b
                t = (e_ - b * dd) / den if den > 1e-9 else e_
                if t < 0.0:
                    if r1 <= 0.0:           # a cone's base stays open (no cap)
                        continue
                    t = 0.0
                if t > ln:
                    t = ln
                s = t * b - dd
                if s <= 0.0:
                    continue
                qx = ox + s * dx - (x0 + t * axx)
                qy = oy + s * dy - (y0 + t * axy)
                qz = oz + s * dz - (z0 + t * axz)
                dist = math.sqrt(qx * qx + qy * qy + qz * qz)
                rho = r0 + (r1 - r0) * t / ln
                pw = s * 2.0 * tan_half / H
                cov = (rho - dist) / pw + 0.5
                if cov <= 0.0:
                    continue
                if cov > 1.0:
                    cov = 1.0
                sh = s - math.sqrt(max(rho * rho - dist * dist, 0.0))
                # depth test: within `tol` of what the pixel holds is the same
                # surface (two segments meeting at a joint): keep the larger
                # coverage, so tube edges stay smooth across joints
                tol = 1.5 * (r0 if r0 > r1 else r1)
                zold = zb[r, c]
                an = cov * alpha[p]
                if sh >= zold + tol:
                    continue
                if sh >= zold - tol and sh >= zold:
                    if an > ab[r, c]:
                        ab[r, c] = an
                    continue
                # the normal at the hit
                hx = ox + sh * dx - (x0 + t * axx)
                hy = oy + sh * dy - (y0 + t * axy)
                hz = oz + sh * dz - (z0 + t * axz)
                ha = hx * axx + hy * axy + hz * axz
                nx, ny, nz = hx - ha * axx, hy - ha * axy, hz - ha * axz
                nn = math.sqrt(nx * nx + ny * ny + nz * nz)
                if nn < 1e-12:
                    nx, ny, nz = -dx, -dy, -dz
                else:
                    nx, ny, nz = nx / nn, ny / nn, nz / nn
                nx = nx * cphi + axx * sphi
                ny = ny * cphi + axy * sphi
                nz = nz * cphi + axz * sphi
                if nx * dx + ny * dy + nz * dz > 0.0:      # facing away: the inside of the far side
                    nx, ny, nz = -nx, -ny, -nz
                ndl = nx * lx + ny * ly + nz * lz
                if ndl < 0.0:
                    ndl = 0.0
                # Blinn-Phong half vector between the light and the viewer
                hvx, hvy, hvz = lx - dx, ly - dy, lz - dz
                hn = math.sqrt(hvx * hvx + hvy * hvy + hvz * hvz)
                spec = 0.0
                if hn > 1e-12:
                    ndh = (nx * hvx + ny * hvy + nz * hvz) / hn
                    if ndh > 0.0:
                        spec = ks * ndh ** shin
                lum = amb[p] + kd * ndl
                zb[r, c] = sh
                hb[r, c] = hflag[p]
                cb[r, c, 0] = min(1.0, cols[p, 0] * lum + spec)
                cb[r, c, 1] = min(1.0, cols[p, 1] * lum + spec)
                cb[r, c, 2] = min(1.0, cols[p, 2] * lum + spec)
                if sh >= zold - tol:            # a nearer part of the same surface
                    if an > ab[r, c]:
                        ab[r, c] = an
                else:
                    ab[r, c] = an


def _rim(out, ab, hb, col, w, alpha):
    """A dark rim around the arrowheads, laid under the tubes: the heads'
    coverage (hb == 1) dilated by w px and softened by a fraction of a pixel.
    The tubes and heads go over it, so it shows only around a head."""
    from scipy import ndimage
    ha = np.where(hb == 1, ab, 0.0).astype(np.float32)
    rows = np.flatnonzero(ha.any(axis=1))
    if len(rows) == 0:
        return
    cols = np.flatnonzero(ha.any(axis=0))
    k = int(math.ceil(w))
    r0, r1 = max(0, rows[0] - k - 2), min(ha.shape[0], rows[-1] + k + 3)
    c0, c1 = max(0, cols[0] - k - 2), min(ha.shape[1], cols[-1] + k + 3)
    yy, xx = np.mgrid[-k:k + 1, -k:k + 1]
    halo = ndimage.maximum_filter(ha[r0:r1, c0:c1], footprint=(xx * xx + yy * yy) <= (w + 0.25) ** 2)
    a = (alpha * ndimage.gaussian_filter(halo, 0.5))[..., None]
    out[r0:r1, c0:c1] = out[r0:r1, c0:c1] * (1.0 - a) + np.asarray(col, np.float32) * a


@njit(cache=True, fastmath=True)
def _over(img, cb, ab):
    H, W = ab.shape
    for r in range(H):
        for c in range(W):
            a = ab[r, c]
            if a > 0.0:
                for k in range(3):
                    img[r, c, k] = img[r, c, k] * (1.0 - a) + cb[r, c, k] * a


def tube_prims(pts, ok, rho, st=TUBE_STYLE):
    """The primitives of the lines: per line a chain of cylinders (radius
    tapered to zero over the last `taper` of either end) and the cones of its
    arrowheads.  Returns (prims [n, 8], is_head [n])."""
    prims, heads = [], []
    for line, okl in zip(pts, ok):
        r = _run_about_seed(okl)
        if r is None:
            continue
        P = line[r[0]:r[1] + 1]
        n = len(P)
        i = np.arange(n)
        m = max(2.0, st["taper"] * n)
        w = np.clip(np.minimum(i, n - 1 - i) / m, 0.0, 1.0)
        rad = rho * w * w * (3.0 - 2.0 * w)
        for k in range(n - 1):
            if rad[k] <= 0 and rad[k + 1] <= 0:
                continue
            prims.append(np.r_[P[k], P[k + 1], rad[k], rad[k + 1]])
            heads.append(False)
        hl, hr = st["head_len"] * rho, st["head_r"] * rho
        mk, tg = arrow_marks(P, hl)
        for p, t in zip(mk, tg):
            prims.append(np.r_[p - 0.4 * hl * t, p + 0.6 * hl * t, hr, 0.0])
            heads.append(True)
    if not prims:
        return np.zeros((0, 8)), np.zeros(0, bool)
    return np.array(prims, np.float64), np.array(heads, bool)


def px_world(cam, lo, hi):
    """World size of a pixel at the box centre's depth."""
    c = 0.5 * (np.asarray(lo, float) + np.asarray(hi, float))
    _, depth = cam.project(c[None])
    return float(depth[0]) * 2.0 * cam.tan_half / cam.height


def draw_tubes(rgb, cam, lo, hi, pts, ok, theme, visibility, r_px=None, head_scale=1.0, st=TUBE_STYLE):
    """The lines as lit tubes with arrowheads over rgb (H, W, 3 float, the
    camera's frame).  visibility(points (n, 3)) -> transmittance (n,), or None.
    r_px: tube radius in px at the box centre (default: the style's, scaled
    with the frame height from 1080); head_scale: the heads' size against
    the style's (smaller for small boxes)."""
    if head_scale != 1.0:
        st = dict(st, head_r=st["head_r"] * head_scale, head_len=st["head_len"] * head_scale)
    out = np.array(rgb, np.float32, copy=True)
    H, W = out.shape[:2]
    if r_px is None:
        r_px = st["r_px"] * max(0.6, H / 1080.0)
    rho = r_px * px_world(cam, lo, hi)
    prims, heads = tube_prims(pts, ok, rho, st)
    if len(prims) == 0:
        return out
    mid = 0.5 * (prims[:, 0:3] + prims[:, 3:6])
    vis = np.ones(len(prims)) if visibility is None else np.clip(visibility(mid), 0.0, 1.0)
    alpha = (vis * st["opacity"]).astype(np.float64)
    tc = TUBE[theme]
    cols = np.where(heads[:, None], np.array(tc["head"])[None], np.array(tc["tube"])[None]).astype(np.float64)
    amb = np.where(heads, st["head_ka"], st["ka"]).astype(np.float64)
    L = -0.35 * cam.right + 0.55 * cam.up - 0.75 * cam.fwd
    L = L / np.linalg.norm(L)
    zb = np.full((H, W), np.inf, np.float64)
    cb = np.zeros((H, W, 3), np.float32)
    ab = np.zeros((H, W), np.float32)
    hb = np.zeros((H, W), np.uint8)
    _prims(zb, cb, ab, hb, np.asarray(cam.pos, np.float64), np.asarray(cam.fwd, np.float64),
           np.asarray(cam.right, np.float64), np.asarray(cam.up, np.float64), float(cam.tan_half),
           float(cam.aspect), W, H, np.ascontiguousarray(prims), alpha, cols, amb, heads.astype(np.uint8),
           float(L[0]), float(L[1]), float(L[2]), st["kd"], tc["ks"], st["shininess"])
    _rim(out, ab, hb, tc["rim"], st["rim_px"] * r_px / st["r_px"], st["rim_alpha"])
    _over(out, cb, ab)
    return out


def look_visibility(cam, lo, hi, states, run, z, look, theme, erange):
    """visibility() for draw_tubes: the transmittance through the look's own
    volume, weighted over the states [(weight, scalars)] that the frame blends."""
    import styles
    origin = (run.x0 + 0.5 * run.dx, run.y0 + 0.5 * run.dy, z[0])
    spacing = (run.dx, run.dy, run.dz)
    specs = [(w, styles.look_spec(look, run, s, theme, erange)) for w, s in states]

    def vis(points):
        acc = np.zeros(len(points))
        for w, (vol, iso_vol, tf, _) in specs:
            acc += w * transmittance(points, cam, lo, hi, vol, iso_vol, tf, origin, spacing)
        return acc
    return vis


def still_tubes(rgb, run, fn, d, s, look, theme, cam, lo, hi, erange, r_px=None, levels=Z_LEVELS):
    """A still's tubes: the velocity read around the box, the lines from the
    seeds about the dump's z_mid, drawn over the look's render."""
    k0, k1 = box_planes(run, lo, hi)
    vel, vo, vs = read_volume(run, fn, k0, k1)
    pts, ok = trace_box(run, vel, vo, vs, d["zmid"], lo, hi, levels)
    vis = look_visibility(cam, lo, hi, [(1.0, s)], run, d["z"], look, theme, erange)
    return draw_tubes(rgb, cam, lo, hi, pts, ok, theme, vis, r_px=r_px)
