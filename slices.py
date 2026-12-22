#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Slice panels of the TRML runs: the four fields in the x-z plane through
the middle of the box (y = L/2), on (z - z_mid)/L, as strips stacked for a
16:9 slide, plus the drawing helpers the gallery and movie scripts share.
"""

import math

import numpy as np

import vis_common as vc

HALF = 3.5          # (z - z_mid)/L shown either side of the layer midpoint


def field_norm(key, data=None, erange=None):
    """(vmin, vmax, ticks, ticklabels) of a field's colour scale."""
    f = vc.FIELDS[key]
    if key == "edot":
        vmin, vmax = erange if erange is not None else vc.edot_range(data)
        ticks, labels = vc.edot_ticks(vmin, vmax)
        return vmin, vmax, ticks, labels
    return f.vmin, f.vmax, f.ticks, f.ticklabels


def xz_slice(d, key, run, half=HALF, j=None):
    """The x-z plane at y index j (default: the middle) as [x, z] on z - z_mid."""
    a = d[key]
    j = a.shape[1] // 2 if j is None else j
    z = d["z"] - d["zmid"]
    sel = (z >= -half - run.dz) & (z <= half + run.dz)
    img = a[sel, j, :].T                                   # rows x, columns z
    zz = z[sel]
    extent = (zz[0] - 0.5 * run.dz, zz[-1] + 0.5 * run.dz, run.x0, run.x1)
    return img, extent


def draw_strip(ax, d, key, run, theme, erange=None, half=HALF, j=None, interp="auto",
               vertical=False):
    """One field's slice on `ax`; returns the image artist."""
    f = vc.FIELDS[key]
    img, extent = xz_slice(d, key, run, half, j)
    vmin, vmax, _, _ = field_norm(key, d[key], erange)
    s = f.scalar(img, floor=vmin - 1.0)
    if vertical:            # z up, x across
        s = s.T
        extent = (extent[2], extent[3], extent[0], extent[1])
    im = ax.imshow(s, origin="lower", extent=extent, cmap=vc.cmap(theme, key),
                   vmin=vmin, vmax=vmax, interpolation=interp, aspect="equal",
                   resample=True)
    return im


def colorbar(fig, ax_or_cax, im, key, theme, data=None, erange=None, orientation="vertical",
             label=True, labelsize=None, cax=True, short=False):
    """A colour bar with the field's ticks and label (log fields ticked in value)."""
    th = vc.THEMES[theme]
    vmin, vmax, ticks, labels = field_norm(key, data, erange)
    if short and key in vc.SHORT_TICKS:
        ticks, labels = vc.SHORT_TICKS[key]
    cb = fig.colorbar(im, cax=ax_or_cax, orientation=orientation) if cax else \
        fig.colorbar(im, ax=ax_or_cax, orientation=orientation)
    cb.set_ticks(ticks)
    cb.set_ticklabels(labels)
    cb.outline.set_edgecolor(th["axis"])
    cb.outline.set_linewidth(0.6)
    cb.ax.tick_params(colors=th["ink2"], length=2.5, width=0.6,
                      labelsize=labelsize)
    if label:
        f = vc.FIELDS[key]
        txt = (f"{f.symbol}" + (f" [{f.unit}]" if f.unit else "")) if short else f.cbar_label
        cb.set_label(txt, color=th["ink"], fontsize=labelsize)
    cb.solids.set_rasterized(True)
    vc.inward_ticks(cb)
    return cb


def run_title(run, d, short=False):
    return run.label(short=short)


def time_label(d):
    return rf"$t = {d['t_tcc']:.1f}\,t_\mathrm{{cc}}$"


def slice_figure(run, d, theme, path, erange=None, dpi=160, size=(12.0, 6.75)):
    """The five fields as stacked x-z strips on one 16:9 slide; streamlines of
    the in-plane flow on v_x / c_s,hot (d["vplane"], flowlines.read_plane)."""
    plt = vc.setup_mpl(theme, base=11.0)
    th = vc.THEMES[theme]
    fig = plt.figure(figsize=size)
    W, H = size
    # geometry in inches: [y label | strips | colour bars + labels], centred
    top, bottom = 0.78, 0.66
    gap = 0.17
    lab_w, cb_w = 0.45, 0.12 + 0.13 + 0.95
    strip_w = W - 0.6 - lab_w - cb_w
    strip_h = strip_w / (2 * HALF) * (run.x1 - run.x0)
    n = len(vc.FIELD_ORDER)
    total = n * strip_h + (n - 1) * gap
    avail = H - top - bottom
    if total > avail:               # shrink to fit the height
        strip_h = (avail - (n - 1) * gap) / n
        strip_w = strip_h * (2 * HALF) / (run.x1 - run.x0)
    left = (W - (lab_w + strip_w + cb_w)) / 2 + lab_w
    y0 = bottom + (avail - (n * strip_h + (n - 1) * gap)) / 2
    axes = []
    for i, key in enumerate(vc.FIELD_ORDER):
        yb = y0 + (n - 1 - i) * (strip_h + gap)
        ax = fig.add_axes([left / W, yb / H, strip_w / W, strip_h / H])
        cax = fig.add_axes([(left + strip_w + 0.12) / W, yb / H, 0.13 / W, strip_h / H])
        im = draw_strip(ax, d, key, run, theme, erange=erange)
        colorbar(fig, cax, im, key, theme, d[key], erange, labelsize=8.8, short=True)
        ax.set_xlim(-HALF, HALF)
        ax.set_yticks([0, 0.5, 1])
        ax.set_yticklabels(["0", "", "1"])
        ax.set_ylabel(r"$x/L$", labelpad=1)
        ax.tick_params(length=3, labelsize=9)
        if i < n - 1:
            ax.set_xticklabels([])
        for s in ax.spines.values():
            s.set_edgecolor(th["axis"])
            s.set_linewidth(0.6)
        pill(ax, vc.FIELDS[key].name, theme, x=0.006, y=0.92, size=10)
        if key == "vx" and "vplane" in d:
            import flowlines
            flowlines.plane_lines(ax, theme, run, d["vplane"], d["z"] - d["zmid"], (-HALF, HALF))
        axes.append(ax)
    axes[-1].set_xlabel(r"$(z - z_\mathrm{mid})\,/\,L$", labelpad=2)
    # title
    fig.text(left / W, (H - 0.36) / H, "Turbulent radiative mixing layer", ha="left",
             va="center", fontsize=15, fontweight="semibold", color=th["ink"])
    fig.text(left / W, (H - 0.64) / H, run.label(),
             ha="left", va="center", fontsize=10.5, color=th["ink2"])
    fig.text((left + strip_w) / W, (H - 0.36) / H, time_label(d), ha="right", va="center",
             fontsize=14, color=th["ink"])
    fig.savefig(path, dpi=dpi, facecolor=th["bg"])
    plt.close(fig)


def pill(ax, s, theme, x=0.012, y=0.94, size=10.5, ha="left", va="top"):
    """A label on a rounded patch of the theme's background (legible on any data)."""
    th = vc.THEMES[theme]
    return ax.text(x, y, s, transform=ax.transAxes, ha=ha, va=va, fontsize=size, color=th["ink"],
                   fontweight="semibold", zorder=10,
                   bbox=dict(boxstyle="round,pad=0.28,rounding_size=0.5", fc=th["bg"], ec="none",
                             alpha=0.8))


def _halo(color="black", lw=2.2, alpha=0.55):
    import matplotlib.patheffects as pe
    return [pe.withStroke(linewidth=lw, foreground=color, alpha=alpha)]
