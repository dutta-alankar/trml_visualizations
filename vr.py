#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""A small CPU volume renderer for the uniform-grid TRML boxes (numba).

What it draws, ray by ray through a perspective camera:

  * emission-absorption of a scalar field s through a transfer function: a
    colour table rgb(s) and an extinction table sigma(s) [per unit world
    length], sampled with trilinear interpolation every `step` (world units)
    and composited front to back (premultiplied colour, early termination at
    an accumulated opacity of 0.995);
  * translucent isosurfaces of the same field at the listed values, located by
    the sign change of s - s_iso between two samples, lit with Phong shading
    from the field's own gradient (central differences), two-sided.

x and y wrap periodically (the TRML box is periodic there), z is clamped.
The volume is indexed [z, y, x], as the idefix XDMF dumps store it.  The
result is a premultiplied RGBA float32 image on a transparent background, so
it can be laid over any slide colour; `over()` composites it on one.
"""

import math

import numpy as np
from numba import njit, prange


# ----------------------------------------------------------------------------
# camera
# ----------------------------------------------------------------------------
class Camera:
    """Pinhole camera: position, unit forward/right/up, vertical field of view."""

    def __init__(self, pos, target, up, fov_deg, width, height, roll_deg=0.0):
        pos = np.asarray(pos, float)
        target = np.asarray(target, float)
        fwd = target - pos
        fwd /= np.linalg.norm(fwd)
        right = np.cross(fwd, np.asarray(up, float))
        right /= np.linalg.norm(right)
        up2 = np.cross(right, fwd)
        if roll_deg:
            a = math.radians(roll_deg)
            right, up2 = (math.cos(a) * right + math.sin(a) * up2,
                          -math.sin(a) * right + math.cos(a) * up2)
        self.pos, self.fwd, self.right, self.up = pos, fwd, right, up2
        self.target = target
        self.fov = fov_deg
        self.tan_half = math.tan(math.radians(fov_deg) / 2.0)
        self.width, self.height = int(width), int(height)
        self.aspect = self.width / self.height

    def scaled(self, factor):
        """The same camera at `factor` times the pixel count per side."""
        c = Camera.__new__(Camera)
        c.__dict__.update(self.__dict__)
        c.width, c.height = int(self.width * factor), int(self.height * factor)
        return c

    def project(self, pts):
        """World points (n, 3) -> pixel (col, row) as floats, and depth along fwd."""
        v = np.asarray(pts, float) - self.pos
        xc, yc, zc = v @ self.right, v @ self.up, v @ self.fwd
        ndc_x = xc / (zc * self.tan_half * self.aspect)
        ndc_y = yc / (zc * self.tan_half)
        col = (ndc_x + 1.0) * 0.5 * self.width - 0.5
        row = (1.0 - ndc_y) * 0.5 * self.height - 0.5
        return np.stack([col, row], axis=-1), zc


def orbit_camera(center, distance, azimuth_deg, elevation_deg, up, fov_deg,
                 width, height, roll_deg=0.0, shift=(0.0, 0.0, 0.0)):
    """Camera on a sphere around `center`.

    The direction to the camera is built in the frame (e1, e2, e3) = (z, y, x)
    of the box, so azimuth turns about the box's x axis (the screen's vertical
    when up = +x) starting from the +y side, and elevation lifts towards +x.
    """
    az, el = math.radians(azimuth_deg), math.radians(elevation_deg)
    # unit vector from the target to the camera, world (x, y, z)
    d = np.array([math.sin(el),
                  math.cos(el) * math.cos(az),
                  math.cos(el) * math.sin(az)])
    target = np.asarray(center, float) + np.asarray(shift, float)
    return Camera(target + distance * d, target, up, fov_deg, width, height, roll_deg)


def _corners(lo, hi):
    lo, hi = np.asarray(lo, float), np.asarray(hi, float)
    return np.array([[(lo, hi)[(i >> 0) & 1][0], (lo, hi)[(i >> 1) & 1][1],
                      (lo, hi)[(i >> 2) & 1][2]] for i in range(8)])


def direction(azimuth_deg, elevation_deg, up):
    """Unit vector from the target to the camera: elevation lifts towards `up`,
    azimuth turns about `up` (0 deg = the +y side when up = +x or +z, else +x)."""
    up = np.asarray(up, float)
    up = up / np.linalg.norm(up)
    ref = np.array([0.0, 1.0, 0.0]) if abs(up[1]) < 0.9 else np.array([1.0, 0.0, 0.0])
    e1 = ref - np.dot(ref, up) * up
    e1 /= np.linalg.norm(e1)
    e2 = np.cross(up, e1)
    az, el = math.radians(azimuth_deg), math.radians(elevation_deg)
    return math.cos(el) * (math.cos(az) * e1 + math.sin(az) * e2) + math.sin(el) * up


def framed_view(lo, hi, view_dir, up, fov_deg, width, height, roll_deg=0.0, fill=0.86,
                offset=(0.0, 0.0), fill_axis="both"):
    """Camera looking at the box [lo, hi] from `view_dir` (target -> camera),
    with distance and aim iterated so the projected box is centred (plus
    `offset`, fractions of the frame) and fills `fill` of the frame along its
    tighter direction ('both'), or of its width ('x') or height ('y')."""
    lo, hi = np.asarray(lo, float), np.asarray(hi, float)
    centre = 0.5 * (lo + hi)
    corners = _corners(lo, hi)
    d = np.asarray(view_dir, float)
    d = d / np.linalg.norm(d)
    dist = 3.0 * np.linalg.norm(hi - lo)
    shift = np.zeros(3)
    cam = None
    for _ in range(60):
        target = centre + shift
        cam = Camera(target + dist * d, target, up, fov_deg, width, height, roll_deg)
        px, _ = cam.project(corners)
        cmin, cmax = px.min(axis=0), px.max(axis=0)
        ex, ey = (cmax[0] - cmin[0]) / width, (cmax[1] - cmin[1]) / height
        ext = {"both": max(ex, ey), "x": ex, "y": ey}[fill_axis]
        mid = 0.5 * (cmin + cmax)
        want = np.array([(0.5 + offset[0]) * width, (0.5 + offset[1]) * height])
        dc, dr = (mid - want) / np.array([width, height])
        if abs(ext - fill) < 5e-4 and abs(dc) < 5e-4 and abs(dr) < 5e-4:
            break
        dist *= (ext / fill) ** 0.8
        span = 2.0 * dist * cam.tan_half
        shift += 0.8 * ((dc * span * cam.aspect) * cam.right - (dr * span) * cam.up)
    return cam


def framed_camera(lo, hi, azimuth_deg, elevation_deg, up, fov_deg, width, height,
                  roll_deg=0.0, fill=0.86, offset=(0.0, 0.0)):
    """An orbit camera whose view of the box [lo, hi] fills `fill` of the frame.

    The camera keeps its direction; its distance and aim are iterated until the
    projected box is centred (plus `offset`, in fractions of the frame) and its
    larger relative extent equals `fill`.
    """
    lo, hi = np.asarray(lo, float), np.asarray(hi, float)
    centre = 0.5 * (lo + hi)
    corners = _corners(lo, hi)
    dist = 3.0 * np.linalg.norm(hi - lo)
    shift = np.zeros(3)
    for _ in range(40):
        cam = orbit_camera(centre, dist, azimuth_deg, elevation_deg, up, fov_deg,
                           width, height, roll_deg, shift)
        px, _ = cam.project(corners)
        cmin, cmax = px.min(axis=0), px.max(axis=0)
        ext = max((cmax[0] - cmin[0]) / width, (cmax[1] - cmin[1]) / height)
        dist *= ext / fill
        # move the aim so the projected centre lands on the frame centre + offset
        mid = 0.5 * (cmin + cmax)
        want = np.array([(0.5 + offset[0]) * width, (0.5 + offset[1]) * height])
        dc, dr = (mid - want) / np.array([width, height])
        span = 2.0 * dist * cam.tan_half
        shift += (dc * span * cam.aspect) * cam.right - (dr * span) * cam.up
        if abs(ext - fill) < 1e-3 and abs(dc) < 1e-3 and abs(dr) < 1e-3:
            break
    return orbit_camera(centre, dist, azimuth_deg, elevation_deg, up, fov_deg,
                        width, height, roll_deg, shift)


# ----------------------------------------------------------------------------
# kernel
# ----------------------------------------------------------------------------
@njit(cache=True, fastmath=True, inline="always")
def _axis(f, n, periodic):
    """Lower index, upper index and weight of voxel coordinate f along one axis."""
    if periodic:
        i = math.floor(f)
        w = f - i
        i0 = int(i) % n
        i1 = (i0 + 1) % n
        return i0, i1, w
    if f <= 0.0:
        return 0, min(1, n - 1), 0.0
    if f >= n - 1:
        return n - 1, n - 1, 0.0
    i0 = int(f)
    return i0, i0 + 1, f - i0


@njit(cache=True, fastmath=True, inline="always")
def _trilinear(vol, fx, fy, fz, per_x, per_y):
    nz, ny, nx = vol.shape
    x0, x1, wx = _axis(fx, nx, per_x)
    y0, y1, wy = _axis(fy, ny, per_y)
    z0, z1, wz = _axis(fz, nz, False)
    c00 = vol[z0, y0, x0] * (1.0 - wx) + vol[z0, y0, x1] * wx
    c01 = vol[z0, y1, x0] * (1.0 - wx) + vol[z0, y1, x1] * wx
    c10 = vol[z1, y0, x0] * (1.0 - wx) + vol[z1, y0, x1] * wx
    c11 = vol[z1, y1, x0] * (1.0 - wx) + vol[z1, y1, x1] * wx
    c0 = c00 * (1.0 - wy) + c01 * wy
    c1 = c10 * (1.0 - wy) + c11 * wy
    return c0 * (1.0 - wz) + c1 * wz


@njit(cache=True, fastmath=True)
def _hash01(a, b):
    """Deterministic per-pixel number in [0, 1) (ray-start jitter, no banding)."""
    h = (a * 73856093) ^ (b * 19349663)
    h = (h ^ (h >> 13)) * 1274126177
    h = h ^ (h >> 16)
    return (h & 0xFFFFFF) / 16777216.0


@njit(cache=True, fastmath=True, inline="always")
def _lut(lut_rgb, lut_sigma, s, s_min, inv_ds):
    """Colour and extinction of scalar s from the tables (linear in s)."""
    nl = lut_sigma.shape[0]
    u = (s - s_min) * inv_ds * (nl - 1)
    if u < 0.0:
        u = 0.0
    if u > nl - 1.0001:
        u = nl - 1.0001
    i0 = int(u)
    w = u - i0
    sig = lut_sigma[i0] * (1.0 - w) + lut_sigma[i0 + 1] * w
    r = lut_rgb[i0, 0] * (1.0 - w) + lut_rgb[i0 + 1, 0] * w
    g = lut_rgb[i0, 1] * (1.0 - w) + lut_rgb[i0 + 1, 1] * w
    b = lut_rgb[i0, 2] * (1.0 - w) + lut_rgb[i0 + 1, 2] * w
    return r, g, b, sig


@njit(cache=True, fastmath=True)
def _cast(dx, dy, dz, px, py, q, ea_vol, iso_vol, wall_vol, origin, spacing, per_x, per_y,
          box_lo, box_hi, cam_pos, lut_rgb, lut_sigma, s_min, inv_ds, gain,
          iso_vals, iso_rgb, iso_alpha, wall_rgb, w_min, inv_dw, wall_alpha, wall_shade,
          light, ka, kd, ks, shininess, step, jitter, max_alpha, depth_k, nxt_up, nxt_dn):
    """March one ray (unit direction d) through the box; premultiplied RGBA."""
    n_iso = iso_vals.shape[0]
    nzv = ea_vol.shape[0]
    hx, hy, hz = spacing[0], spacing[1], spacing[2]
    use_ea = lut_sigma.shape[0] > 1
    use_wall = wall_alpha > 0.0
    # slab intersection with the box; remember the exit face
    t0 = -1e30
    t1 = 1e30
    exit_axis = 0
    ok = True
    for a in range(3):
        o = cam_pos[a]
        d = dx if a == 0 else (dy if a == 1 else dz)
        lo = box_lo[a]
        hi = box_hi[a]
        if abs(d) < 1e-12:
            if o < lo or o > hi:
                ok = False
        else:
            ta = (lo - o) / d
            tb = (hi - o) / d
            if ta > tb:
                ta, tb = tb, ta
            if ta > t0:
                t0 = ta
            if tb < t1:
                t1 = tb
                exit_axis = a
    if not ok or t1 <= max(t0, 0.0):
        return 0.0, 0.0, 0.0, 0.0
    tstart = max(t0, 0.0)
    t = tstart
    if jitter:
        t += step * _hash01(px * 4 + q, py)
    cr = 0.0
    cg = 0.0
    cb = 0.0
    A = 0.0
    first = True
    s_prev = 0.0
    while t < t1 and A < max_alpha:
        wx = cam_pos[0] + dx * t
        wy = cam_pos[1] + dy * t
        wz = cam_pos[2] + dz * t
        fx = (wx - origin[0]) / hx
        fy = (wy - origin[1]) / hy
        fz = (wz - origin[2]) / hz
        # empty-space skipping: jump over z-planes where nothing is drawn
        kz = int(math.floor(fz + 0.5))
        if kz < 0:
            kz = 0
        if kz > nzv - 1:
            kz = nzv - 1
        if nxt_up[kz] != kz:
            if dz > 1e-9:
                kt = nxt_up[kz]
                if kt >= nzv:
                    break
                tn = (origin[2] + (kt - 1.0) * hz - cam_pos[2]) / dz
            elif dz < -1e-9:
                kt = nxt_dn[kz]
                if kt < 0:
                    break
                tn = (origin[2] + (kt + 1.0) * hz - cam_pos[2]) / dz
            else:
                break
            if tn < t + step:
                tn = t + step
            if jitter:
                tn += step * _hash01(px * 4 + q + 17, py + 31)
            t = tn
            first = True
            continue
        dim = 1.0
        if depth_k > 0.0:
            dim = math.exp(-depth_k * (t - tstart))
        # --- isosurfaces crossed since the previous sample
        if n_iso > 0:
            si = _trilinear(iso_vol, fx, fy, fz, per_x, per_y)
            if not first:
                for k in range(n_iso):
                    v = iso_vals[k]
                    if (s_prev - v) * (si - v) < 0.0:
                        f = (v - s_prev) / (si - s_prev)
                        back = (1.0 - f) * step
                        qx = fx - dx * back / hx
                        qy = fy - dy * back / hy
                        qz = fz - dz * back / hz
                        gx = (_trilinear(iso_vol, qx + 0.5, qy, qz, per_x, per_y)
                              - _trilinear(iso_vol, qx - 0.5, qy, qz, per_x, per_y)) / hx
                        gy = (_trilinear(iso_vol, qx, qy + 0.5, qz, per_x, per_y)
                              - _trilinear(iso_vol, qx, qy - 0.5, qz, per_x, per_y)) / hy
                        gz = (_trilinear(iso_vol, qx, qy, qz + 0.5, per_x, per_y)
                              - _trilinear(iso_vol, qx, qy, qz - 0.5, per_x, per_y)) / hz
                        gn = math.sqrt(gx * gx + gy * gy + gz * gz)
                        if gn > 0.0:
                            gx /= gn
                            gy /= gn
                            gz /= gn
                        if gx * dx + gy * dy + gz * dz > 0.0:
                            gx = -gx
                            gy = -gy
                            gz = -gz
                        ndl = gx * light[0] + gy * light[1] + gz * light[2]
                        if ndl < 0.0:
                            ndl = 0.0
                        hhx = light[0] - dx
                        hhy = light[1] - dy
                        hhz = light[2] - dz
                        hn = math.sqrt(hhx * hhx + hhy * hhy + hhz * hhz)
                        ndh = (gx * hhx + gy * hhy + gz * hhz) / hn
                        if ndh < 0.0:
                            ndh = 0.0
                        spec = ks * ndh ** shininess
                        sh = (ka + kd * ndl) * dim
                        wgt = (1.0 - A) * iso_alpha[k]
                        cr += wgt * (iso_rgb[k, 0] * sh + spec * dim)
                        cg += wgt * (iso_rgb[k, 1] * sh + spec * dim)
                        cb += wgt * (iso_rgb[k, 2] * sh + spec * dim)
                        A += wgt
            s_prev = si
        # --- emission-absorption of the step
        if use_ea:
            s = _trilinear(ea_vol, fx, fy, fz, per_x, per_y)
            r, g, b, sig = _lut(lut_rgb, lut_sigma, s, s_min, inv_ds)
            if sig > 0.0:
                a = 1.0 - math.exp(-sig * step)
                wgt = (1.0 - A) * a
                cr += wgt * r * gain * dim
                cg += wgt * g * gain * dim
                cb += wgt * b * gain * dim
                A += wgt
        first = False
        t += step
    # --- the box's far wall, painted with the wall field
    if use_wall and A < max_alpha:
        wx = cam_pos[0] + dx * t1
        wy = cam_pos[1] + dy * t1
        wz = cam_pos[2] + dz * t1
        sw = _trilinear(wall_vol, (wx - origin[0]) / hx, (wy - origin[1]) / hy,
                        (wz - origin[2]) / hz, per_x, per_y)
        u = (sw - w_min) * inv_dw * (wall_rgb.shape[0] - 1)
        if u < 0.0:
            u = 0.0
        if u > wall_rgb.shape[0] - 1.0001:
            u = wall_rgb.shape[0] - 1.0001
        i0 = int(u)
        w = u - i0
        shade = wall_shade[exit_axis]
        wgt = (1.0 - A) * wall_alpha
        cr += wgt * shade * (wall_rgb[i0, 0] * (1.0 - w) + wall_rgb[i0 + 1, 0] * w)
        cg += wgt * shade * (wall_rgb[i0, 1] * (1.0 - w) + wall_rgb[i0 + 1, 1] * w)
        cb += wgt * shade * (wall_rgb[i0, 2] * (1.0 - w) + wall_rgb[i0 + 1, 2] * w)
        A += wgt
    return cr, cg, cb, A


@njit(parallel=True, cache=True, fastmath=True)
def _render(ea_vol, iso_vol, wall_vol, origin, spacing, per_x, per_y, box_lo, box_hi,
            cam_pos, cam_fwd, cam_right, cam_up, tan_half, aspect, W, H,
            lut_rgb, lut_sigma, s_min, s_max, gain,
            iso_vals, iso_rgb, iso_alpha,
            wall_rgb, w_min, w_max, wall_alpha, wall_shade,
            light, ka, kd, ks, shininess,
            step, jitter, max_alpha, depth_k, nxt_up, nxt_dn, subx, suby, out):
    inv_ds = 1.0 / (s_max - s_min)
    inv_dw = 1.0 / (w_max - w_min)
    nsub = subx.shape[0]
    for ii in prange(H):
        # rows interleaved over the threads (the box covers the middle rows)
        py = (ii * 7) % H if H % 7 != 0 else (ii * 11) % H
        for px in range(W):
            ar = 0.0
            ag = 0.0
            ab = 0.0
            aa = 0.0
            for q in range(nsub):
                sx = ((px + subx[q]) / W * 2.0 - 1.0) * tan_half * aspect
                sy = (1.0 - (py + suby[q]) / H * 2.0) * tan_half
                dx = cam_fwd[0] + sx * cam_right[0] + sy * cam_up[0]
                dy = cam_fwd[1] + sx * cam_right[1] + sy * cam_up[1]
                dz = cam_fwd[2] + sx * cam_right[2] + sy * cam_up[2]
                nrm = math.sqrt(dx * dx + dy * dy + dz * dz)
                r, g, b, a = _cast(dx / nrm, dy / nrm, dz / nrm, px, py, q, ea_vol, iso_vol, wall_vol,
                                   origin, spacing, per_x, per_y, box_lo, box_hi, cam_pos,
                                   lut_rgb, lut_sigma, s_min, inv_ds, gain,
                                   iso_vals, iso_rgb, iso_alpha, wall_rgb, w_min, inv_dw,
                                   wall_alpha, wall_shade, light, ka, kd, ks, shininess,
                                   step, jitter, max_alpha, depth_k, nxt_up, nxt_dn)
                ar += r
                ag += g
                ab += b
                aa += a
            out[py, px, 0] = ar / nsub
            out[py, px, 1] = ag / nsub
            out[py, px, 2] = ab / nsub
            out[py, px, 3] = aa / nsub


# ----------------------------------------------------------------------------
# transfer functions
# ----------------------------------------------------------------------------
class TransferFunction:
    """Colour and extinction tables over [s_min, s_max] of the rendered scalar.

    `cmap` colours the volume; `sigma(u)` (u = normalised scalar in [0, 1])
    is the extinction per unit world length (L = 1).  `isos` is a list of
    (value, rgb, alpha) isosurfaces, values in the scalar's own units.
    """

    def __init__(self, s_min, s_max, cmap, sigma, isos=(), n=1024):
        self.s_min, self.s_max = float(s_min), float(s_max)
        if sigma is None:                    # isosurfaces only
            n = 1
        u = np.linspace(0.0, 1.0, n)
        self.rgb = np.ascontiguousarray(np.asarray(cmap(u))[:, :3], dtype=np.float32)
        self.sigma = (np.zeros(1, np.float32) if sigma is None else
                      np.ascontiguousarray(np.clip(sigma(u), 0.0, None), dtype=np.float32))
        self.iso_vals = np.array([i[0] for i in isos], dtype=np.float32)
        self.iso_rgb = np.array([i[1][:3] for i in isos], dtype=np.float32).reshape(-1, 3)
        self.iso_alpha = np.array([i[2] for i in isos], dtype=np.float32)


def gaussian_bumps(centres, widths, heights):
    """sigma(u) as a sum of Gaussians in the normalised scalar u."""
    centres, widths, heights = (np.atleast_1d(np.asarray(a, float)) for a in (centres, widths, heights))

    def f(u):
        u = np.asarray(u, float)[..., None]
        return (heights * np.exp(-0.5 * ((u - centres) / widths) ** 2)).sum(axis=-1)
    return f


# ----------------------------------------------------------------------------
# driver
# ----------------------------------------------------------------------------
def _no_skip(nz):
    k = np.arange(nz, dtype=np.int64)
    return k, k.copy()


def _skip_tables(ea_vol, iso_vol, tf, rel=1e-3):
    """Per z-plane: draw anything?  A plane is kept when, over it and its two
    neighbours, the range of the rendered scalar meets the transfer function's
    opacity (above `rel` of its peak) or straddles an isosurface value.  The
    trilinear interpolant only takes values inside that range, so the skipped
    planes are exactly empty.  Returns (next kept plane at or above k, next
    kept plane at or below k), nz meaning none above and -1 none below."""
    nz = ea_vol.shape[0]

    def ranges(v):
        a = v.reshape(nz, -1)
        mn, mx = a.min(axis=1), a.max(axis=1)
        mn3, mx3 = mn.copy(), mx.copy()
        mn3[1:] = np.minimum(mn3[1:], mn[:-1])
        mn3[:-1] = np.minimum(mn3[:-1], mn[1:])
        mx3[1:] = np.maximum(mx3[1:], mx[:-1])
        mx3[:-1] = np.maximum(mx3[:-1], mx[1:])
        return mn3, mx3

    keep = np.zeros(nz, bool)
    if tf.sigma.shape[0] > 1 and tf.sigma.max() > 0:
        mn3, mx3 = ranges(ea_vol)
        nl = tf.sigma.shape[0]
        on = tf.sigma > rel * tf.sigma.max()
        # cumulative count of "on" table entries -> any on in [i0, i1]
        c = np.concatenate([[0], np.cumsum(on)])
        f = lambda s: np.clip(((s - tf.s_min) / (tf.s_max - tf.s_min) * (nl - 1)), 0, nl - 1)
        i0 = np.floor(f(mn3)).astype(np.int64)
        i1 = np.ceil(f(mx3)).astype(np.int64)
        keep |= (c[i1 + 1] - c[i0]) > 0
    if tf.iso_vals.size:
        mn3, mx3 = ranges(iso_vol)
        for v in tf.iso_vals:
            keep |= (mn3 <= v) & (mx3 >= v)
    # one more plane of margin either side
    k2 = keep.copy()
    k2[1:] |= keep[:-1]
    k2[:-1] |= keep[1:]
    idx = np.arange(nz)
    up = np.where(k2, idx, nz)
    up = np.minimum.accumulate(up[::-1])[::-1]
    dn = np.where(k2, idx, -1)
    dn = np.maximum.accumulate(dn)
    return up.astype(np.int64), dn.astype(np.int64)


def render(vol, origin, spacing, box_lo, box_hi, cam, tf, periodic=(True, True),
           iso_vol=None, wall_vol=None, wall_cmap=None, wall_range=None, wall_alpha=0.0,
           wall_shade=(0.80, 0.62, 0.95), gain=1.0, depth_k=0.0,
           light_dir=None, ka=0.38, kd=0.72, ks=0.28, shininess=28.0,
           step_voxels=0.35, ssaa=2, jitter=True, max_alpha=0.995, skip=True, nsub=None):
    """Render `vol` ([z, y, x], cell centres at origin + (i + 1/2) spacing).

    `tf` colours `vol` (emission-absorption) and draws its isosurfaces, on
    `iso_vol` if given (another field on the same grid) or on `vol`.  With
    `wall_alpha` > 0 the far walls of the box are painted with `wall_vol`
    (default `vol`) through `wall_cmap` over `wall_range`, each wall dimmed by
    `wall_shade` (x, y, z faces).  `depth_k` dims what lies deeper along the
    ray by exp(-depth_k * depth).  Returns a premultiplied RGBA float32 image
    (cam.height, cam.width, 4), supersampled `ssaa` x `ssaa` per pixel.
    """
    vol = np.ascontiguousarray(vol, dtype=np.float32)
    iso_vol = vol if iso_vol is None else np.ascontiguousarray(iso_vol, dtype=np.float32)
    wall_vol = vol if wall_vol is None else np.ascontiguousarray(wall_vol, dtype=np.float32)
    if wall_cmap is None:
        wall_rgb = np.zeros((2, 3), np.float32)
        w_min, w_max = 0.0, 1.0
    else:
        w_min, w_max = wall_range
        wall_rgb = np.ascontiguousarray(np.asarray(wall_cmap(np.linspace(0, 1, 1024)))[:, :3],
                                        dtype=np.float32)
    origin = np.asarray(origin, np.float64)        # world position of the [0,0,0] centre
    spacing = np.asarray(spacing, np.float64)      # (dx, dy, dz)
    c = cam
    out = np.zeros((c.height, c.width, 4), np.float32)
    # sub-pixel rays: 1 (centre), 2 (rotated grid), 4 (2 x 2 grid), 9 (3 x 3)
    pats = {1: ([0.5], [0.5]), 2: ([0.25, 0.75], [0.25, 0.75]),
            4: ([0.25, 0.75, 0.25, 0.75], [0.25, 0.25, 0.75, 0.75]),
            9: ([1 / 6, 0.5, 5 / 6] * 3, [1 / 6] * 3 + [0.5] * 3 + [5 / 6] * 3)}
    nsub = {1: 1, 2: 4, 3: 9}.get(ssaa, ssaa) if nsub is None else nsub
    subx, suby = (np.array(a, np.float64) for a in pats[nsub])
    if light_dir is None:
        # key light fixed to the camera: from the upper left, towards the viewer
        # (the same shading in every view and all along a camera move)
        L = -0.35 * cam.right + 0.55 * cam.up - 0.75 * cam.fwd
    else:
        L = np.asarray(light_dir, np.float64)
    L = np.asarray(L, np.float64) / np.linalg.norm(L)
    step = float(step_voxels * spacing.min())
    nxt_up, nxt_dn = _skip_tables(vol, iso_vol, tf) if skip else _no_skip(vol.shape[0])
    _render(vol, iso_vol, wall_vol, origin, spacing, bool(periodic[0]), bool(periodic[1]),
            np.asarray(box_lo, np.float64), np.asarray(box_hi, np.float64),
            c.pos, c.fwd, c.right, c.up, c.tan_half, c.aspect, c.width, c.height,
            tf.rgb, tf.sigma, tf.s_min, tf.s_max, float(gain),
            tf.iso_vals, tf.iso_rgb, tf.iso_alpha,
            wall_rgb, float(w_min), float(w_max), float(wall_alpha),
            np.asarray(wall_shade, np.float64),
            L, ka, kd, ks, shininess, step, bool(jitter), float(max_alpha), float(depth_k),
            nxt_up, nxt_dn, subx, suby, out)
    return out


def over(img, bg):
    """Premultiplied RGBA over an opaque background (a colour or an RGB image) -> RGB."""
    bg = np.asarray(bg, np.float32)
    if bg.ndim == 1:
        bg = bg[:3]
    return np.clip(img[..., :3] + (1.0 - img[..., 3:4]) * bg[..., :3], 0.0, 1.0)


def to_straight_rgba8(img):
    """Premultiplied float RGBA -> straight-alpha uint8 RGBA (for PNG)."""
    a = img[..., 3:4]
    rgb = np.where(a > 1e-6, img[..., :3] / np.maximum(a, 1e-6), 0.0)
    out = np.concatenate([np.clip(rgb, 0, 1), np.clip(a, 0, 1)], axis=-1)
    return (out * 255.0 + 0.5).astype(np.uint8)


# ----------------------------------------------------------------------------
# box outline
# ----------------------------------------------------------------------------
@njit(cache=True, fastmath=True)
def draw_lines(img, seg, col, width, alpha):
    """Antialiased segments (c0, r0, c1, r1) of `width` px on img (H, W, 3),
    by coverage = clip(width/2 + 0.5 - distance, 0, 1)."""
    H, W = img.shape[0], img.shape[1]
    hw = 0.5 * width
    for s in range(seg.shape[0]):
        c0, r0, c1, r1 = seg[s, 0], seg[s, 1], seg[s, 2], seg[s, 3]
        dc, dr = c1 - c0, r1 - r0
        L2 = dc * dc + dr * dr
        cmin = int(max(0.0, min(c0, c1) - hw - 2))
        cmax = int(min(W - 1.0, max(c0, c1) + hw + 2))
        rmin = int(max(0.0, min(r0, r1) - hw - 2))
        rmax = int(min(H - 1.0, max(r0, r1) + hw + 2))
        if cmax < cmin or rmax < rmin:
            continue
        for r in range(rmin, rmax + 1):
            for c in range(cmin, cmax + 1):
                if L2 > 0:
                    t = ((c - c0) * dc + (r - r0) * dr) / L2
                    t = 0.0 if t < 0.0 else (1.0 if t > 1.0 else t)
                else:
                    t = 0.0
                pc, pr = c0 + t * dc - c, r0 + t * dr - r
                dist = math.sqrt(pc * pc + pr * pr)
                cov = hw + 0.5 - dist
                if cov <= 0.0:
                    continue
                if cov > 1.0:
                    cov = 1.0
                a = cov * alpha
                for k in range(3):
                    img[r, c, k] = img[r, c, k] * (1.0 - a) + col[k] * a
_EDGES = ((0, 1), (2, 3), (4, 5), (6, 7),      # along x
          (0, 2), (1, 3), (4, 6), (5, 7),      # along y
          (0, 4), (1, 5), (2, 6), (3, 7))      # along z
# faces as (axis, side) and the edges that bound them
_FACE_EDGES = {(0, 0): (4, 6, 8, 10), (0, 1): (5, 7, 9, 11),
               (1, 0): (0, 2, 8, 9), (1, 1): (1, 3, 10, 11),
               (2, 0): (0, 1, 4, 5), (2, 1): (2, 3, 6, 7)}


def box_edges(lo, hi, cam):
    """The 12 edges of the box as pixel segments, split into hidden and visible.

    An edge is hidden when both faces it bounds turn away from the camera.
    Returns (front, back): lists of ((c0, r0), (c1, r1)).
    """
    lo, hi = np.asarray(lo, float), np.asarray(hi, float)
    corners = np.array([[(lo, hi)[(i >> 0) & 1][0], (lo, hi)[(i >> 1) & 1][1],
                         (lo, hi)[(i >> 2) & 1][2]] for i in range(8)])
    px, _ = cam.project(corners)
    # a face turns towards the camera when the camera lies beyond its plane
    facing = {(axis, side): (cam.pos[axis] > hi[axis]) if side else (cam.pos[axis] < lo[axis])
              for (axis, side) in _FACE_EDGES}
    front, back = [], []
    for e, (a, b) in enumerate(_EDGES):
        faces = [f for f, es in _FACE_EDGES.items() if e in es]
        vis = any(facing[f] for f in faces)
        (front if vis else back).append((tuple(px[a]), tuple(px[b])))
    return front, back
