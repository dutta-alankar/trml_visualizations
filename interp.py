#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""In-between frames for smooth movies: mean-flow-compensated interpolation
of two consecutive dumps.

The dumps are 0.05 t_cc apart, and in that time the two phases slide past
each other by +-0.25 L along x (the shear), so a plain cross-fade of two
dumps would show every structure twice.  Each z-plane of both dumps is
therefore shifted along x (periodic, linear in x) by the plane's mean x
velocity over the fraction of the interval it covers, and the shifted fields
are blended:

    f(t_i + a dt) = (1 - a) f_i(x - a dt u(z)) + a f_{i+1}(x + (1 - a) dt u(z)),

with u(z) the x-y mean of v_x in the plane, averaged over the two dumps.  The
bulk advection is then carried exactly and only the turbulent residual is
blended.

The movies blend in image space: states() gives the two shifted dumps, each
is rendered (or colour-mapped), and the images are blended with weights
(1 - a, a).  Blending the scalars instead (between()) would invent gas: a
front that moved between the dumps would leave cells at the mean of the cold
and hot log T, i.e. 1e5 K "mixed gas" that exists in neither dump, flickering
on every in-between frame.  Image blending only superposes the two real
states (a soft motion blur of the residual motion).
"""

import math

import numpy as np
from numba import njit, prange


@njit(parallel=True, cache=True, fastmath=True)
def _shift_blend(a, b, sa, sb, alpha, out):
    nz, ny, nx = a.shape
    for k in prange(nz):
        fa = math.floor(sa[k])
        wa = sa[k] - fa
        fb = math.floor(sb[k])
        wb = sb[k] - fb
        ia = int(fa)
        ib = int(fb)
        for j in range(ny):
            for i in range(nx):
                # value at x_i of a field shifted by s: f(x_i - s)
                i0 = (i - ia) % nx
                i1 = (i - ia - 1) % nx
                va = a[k, j, i0] * (1.0 - wa) + a[k, j, i1] * wa
                i0 = (i - ib) % nx
                i1 = (i - ib - 1) % nx
                vb = b[k, j, i0] * (1.0 - wb) + b[k, j, i1] * wb
                out[k, j, i] = (1.0 - alpha) * va + alpha * vb


def between(sa_field, sb_field, u_cells_per_dt, alpha):
    """Field at fraction `alpha` of the interval between two dumps.

    sa_field, sb_field: the two dumps' scalars [z, y, x] (same window);
    u_cells_per_dt: per-plane mean x displacement over the interval, in cells.
    """
    if alpha <= 0.0:
        return sa_field
    if alpha >= 1.0:
        return sb_field
    u = np.asarray(u_cells_per_dt, np.float64)
    out = np.empty_like(sa_field, dtype=np.float32)
    _shift_blend(np.ascontiguousarray(sa_field, np.float32), np.ascontiguousarray(sb_field, np.float32),
                 alpha * u, -(1.0 - alpha) * u, float(alpha), out)
    return out


def shift(field, s_cells):
    """field [z, y, x] shifted along x by s_cells[k] in plane k: f(x - s), periodic."""
    s = np.asarray(s_cells, np.float64)
    a = np.ascontiguousarray(field, np.float32)
    out = np.empty_like(a)
    _shift_blend(a, a, s, s, 0.0, out)
    return out


def states(sa_field, sb_field, u_cells_per_dt, alpha):
    """The two dumps carried to fraction alpha of the interval: [(1 - alpha,
    A shifted by alpha u), (alpha, B shifted back by (1 - alpha) u)]."""
    u = np.asarray(u_cells_per_dt, np.float64)
    return [(1.0 - alpha, shift(sa_field, alpha * u)), (alpha, shift(sb_field, -(1.0 - alpha) * u))]


def plane_velocity(vx):
    """x-y mean of v_x per plane (code units)."""
    return vx.reshape(vx.shape[0], -1).mean(axis=1)
