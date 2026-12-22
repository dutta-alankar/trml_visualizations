#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Slides (1920 x 1080 PNG) of the TRML runs, in the dark and light themes.

  slice slide            the four fields in the x-z plane at y = L/2 (slices.py)
  3D panel               the four fields rendered in 3D from one camera, 2 x 2
  3D still               one look full frame
  slice time series      rows: t/t_cc = 0.5, 1, 2, 4, 7, 10; columns: the fields
  3D time series         one look at those six times, one camera
  slice comparison       one field, columns = runs (z up)
  3D comparison          one look, columns = runs standing side by side

Every 3D image of one slide uses one camera; views change only in movies.
"""

import math

import numpy as np
from PIL import Image, ImageDraw

import vis_common as vc
import compose
import slices

W, H = 1920, 1080
DPI = 160
FIG = (W / DPI, H / DPI)


def _save(fig, plt, path, theme):
    fig.savefig(path, dpi=DPI, facecolor=vc.THEMES[theme]["bg"])
    plt.close(fig)


def _resize(rgb, w, h):
    im = Image.fromarray((np.clip(rgb, 0, 1) * 255 + 0.5).astype(np.uint8))
    return np.asarray(im.resize((w, h), Image.LANCZOS))


def _title(fig, theme, title, sub=None, right=None, x0=0.045, y0=0.952, size=19):
    th = vc.THEMES[theme]
    fig.text(x0, y0, title, fontsize=size, fontweight="semibold", color=th["ink"], va="center")
    if sub:
        fig.text(x0, y0 - 0.046, sub, fontsize=11.5, color=th["ink2"], va="center")
    if right:
        fig.text(1 - x0, y0, right, fontsize=16, color=th["ink"], va="center", ha="right")


def _pill(ax, s, theme, x=0.012, y=0.94, size=10.5, ha="left", va="top"):
    return slices.pill(ax, s, theme, x, y, size, ha, va)


def _noaxes(ax, theme):
    ax.set_xticks([])
    ax.set_yticks([])
    for s in ax.spines.values():
        s.set_visible(False)


def _cbar_h(fig, rect, key, theme, erange=None, fontsize=10, label=None, max_ticks=None):
    return compose.add_cbar(fig, rect, key, theme, erange, label=label, fontsize=fontsize, max_ticks=max_ticks)


TS_TIMES = (0.5, 1.0, 2.0, 4.0, 7.0, 10.0)        # t / t_cc of the time-series slides


# ----------------------------------------------------------------------------
# 3D panel: the five fields from one camera
# ----------------------------------------------------------------------------
# the five fields in 3D as on the slice slide: one strip per field, a long box
# lying along z in each, its colour bar on the right
VF_STRIP_H = 1.05           # strip height [in] (as tall as the five fit under the title)
VF_ASPECT = 5.5             # strip width / height: the 'strip' view's 7 L box, a margin
VF_SCALE = 2                # renders at twice the slide's pixels


def volume_strip_px():
    """(width, height) in px of a strip's render."""
    return (int(round(VF_STRIP_H * VF_ASPECT * DPI * VF_SCALE)), int(round(VF_STRIP_H * DPI * VF_SCALE)))


def volume_panel(run, d, renders, theme, path, erange):
    """renders: look -> RGB float (volume_strip_px) of the five fields, each
    seen by the 'strip' camera; five strips stacked as on the slice slide,
    each with the field's name on its left and its colour bar on its right."""
    import matplotlib as mpl
    plt = vc.setup_mpl(theme)
    fig = plt.figure(figsize=FIG)
    Wi, Hi = FIG
    _title(fig, theme, "Turbulent radiative mixing layer in 3D", run.label(), slices.time_label(d))
    n = len(vc.FIELD_ORDER)
    th = vc.THEMES[theme]
    top, bottom, gap = 0.98, 0.14, 0.1                      # inches
    sh = min(VF_STRIP_H, (Hi - top - bottom - (n - 1) * gap) / n)
    sw = sh * VF_ASPECT
    lab_w = 1.35                                             # the names, right-aligned
    cb_w = 0.12 + 0.13 + 1.0                                 # gap, bar, its labels
    left = (Wi - (lab_w + sw + cb_w)) / 2 + lab_w
    y0 = bottom + (Hi - top - bottom - (n * sh + (n - 1) * gap)) / 2
    for i, look in enumerate(vc.FIELD_ORDER):
        yb = y0 + (n - 1 - i) * (sh + gap)
        ax = fig.add_axes([left / Wi, yb / Hi, sw / Wi, sh / Hi])
        img = _resize(renders[look], int(round(sw * DPI * VF_SCALE)), int(round(sh * DPI * VF_SCALE)))
        ax.imshow(img, interpolation="lanczos", aspect="auto")
        _noaxes(ax, theme)
        name = compose.LOOK_TITLE[look].replace("Passive scalar", "Passive\nscalar") \
            .replace("Cooling emissivity", "Cooling\nemissivity")
        fig.text((left - 0.12) / Wi, (yb + 0.5 * sh) / Hi, name, ha="right", va="center", fontsize=11.5,
                 fontweight="semibold", color=th["ink"], linespacing=1.15)
        cax = fig.add_axes([(left + sw + 0.12) / Wi, (yb + 0.06 * sh) / Hi, 0.13 / Wi, 0.88 * sh / Hi])
        vmin, vmax, _, _ = slices.field_norm(look, None, erange)
        sm = mpl.cm.ScalarMappable(norm=mpl.colors.Normalize(vmin, vmax), cmap=vc.cmap(theme, look))
        slices.colorbar(fig, cax, sm, look, theme, None, erange, labelsize=8.5, short=True)
    _save(fig, plt, path, theme)


# ----------------------------------------------------------------------------
# 3D still: one look, full frame
# ----------------------------------------------------------------------------
def look_still(run, d, rgb, look, theme, path, erange):
    frame = compose.apply_layer(rgb, compose.layer_single(theme, look, run.label(),
                                                          erange if look in ("edot", "glow") else None))
    pil = Image.fromarray((np.clip(frame, 0, 1) * 255 + 0.5).astype(np.uint8)).convert("RGBA")
    over = Image.new("RGBA", pil.size, (0, 0, 0, 0))
    compose.time_label(ImageDraw.Draw(over), (W - 60, 58), d["t_tcc"], 30, theme)
    Image.alpha_composite(pil, over).convert("RGB").save(path)


# ----------------------------------------------------------------------------
# time series
# ----------------------------------------------------------------------------
def timeseries_slices(run, ds, theme, path, erange, zwin=(-2.5, 1.5)):
    """Rows: the snapshots in ds; columns: the five fields (x-z, z across),
    streamlines of the in-plane flow on v_x / c_s,hot."""
    plt = vc.setup_mpl(theme)
    th = vc.THEMES[theme]
    fig = plt.figure(figsize=FIG)
    _title(fig, theme, "Time evolution: slices", run.label())
    n = len(ds)
    left, right, top, bottom = 0.075, 0.015, 0.185, 0.125
    gx, gy = 0.012, 0.012
    nf = len(vc.FIELD_ORDER)
    cw = (1 - left - right - (nf - 1) * gx) / nf
    span = zwin[1] - zwin[0]
    ch_in = cw * W / span                       # 1 L tall in pixels
    ch = ch_in / H
    avail = 1 - top - bottom
    if n * ch + (n - 1) * gy > avail:
        ch = (avail - (n - 1) * gy) / n
        cw = ch * H * span / W
    x_start = left + (1 - left - right - (nf * cw + (nf - 1) * gx)) / 2
    y_top = 1 - top
    for c, key in enumerate(vc.FIELD_ORDER):
        x = x_start + c * (cw + gx)
        for r, d in enumerate(ds):
            y = y_top - (r + 1) * ch - r * gy
            ax = fig.add_axes([x, y, cw, ch])
            im = slices.draw_strip(ax, d, key, run, theme, erange=erange, half=max(-zwin[0], zwin[1]) + 0.1)
            ax.set_xlim(*zwin)
            ax.set_ylim(run.x0, run.x1)
            _noaxes(ax, theme)
            if key == "vx" and "vplane" in d:
                import flowlines
                flowlines.plane_lines(ax, theme, run, d["vplane"], d["z"] - d["zmid"], zwin, scale=0.7)
            for s in ax.spines.values():
                s.set_visible(True)
                s.set_edgecolor(th["axis"])
                s.set_linewidth(0.5)
            if c == 0:
                fig.text(x - 0.008, y + ch / 2, rf"${d['t_tcc']:.3g}\,t_\mathrm{{cc}}$", ha="right",
                         va="center", fontsize=11, color=th["ink"])
            if r == n - 1:
                yb = y - 0.07
                _cbar_h(fig, [x + 0.1 * cw, yb, 0.8 * cw, 0.012], key, theme,
                        erange if key == "edot" else None, fontsize=8.5, max_ticks=5)
        fig.text(x + cw / 2, y_top + 0.012, vc.FIELDS[key].name, ha="center", va="bottom",
                 fontsize=12, fontweight="semibold", color=th["ink"])
    _save(fig, plt, path, theme)


def timeseries_volume(run, renders, ds, look, theme, path, erange):
    """Six renders (one camera) at the times of ds, 3 x 2."""
    plt = vc.setup_mpl(theme)
    th = vc.THEMES[theme]
    fig = plt.figure(figsize=FIG)
    _title(fig, theme, f"Time evolution in 3D: {compose.LOOK_TITLE[look].lower()}", run.label())
    pw = 0.318
    ph = pw * W / H * 9 / 16
    xs = [0.5 - 1.5 * pw - 0.01 + k * (pw + 0.01) for k in range(3)]
    ys = [0.49, 0.125]
    for k, (rgb, d) in enumerate(zip(renders, ds)):
        ax = fig.add_axes([xs[k % 3], ys[k // 3], pw, ph])
        ax.imshow(_resize(rgb, int(pw * W * 2), int(ph * H * 2)), interpolation="lanczos", aspect="auto")
        _noaxes(ax, theme)
        _pill(ax, rf"$t = {d['t_tcc']:.3g}\,t_\mathrm{{cc}}$", theme, size=11)
    key = "edot" if look in ("edot", "glow") else look
    _cbar_h(fig, [0.35, 0.045, 0.3, 0.014], key, theme, erange if key == "edot" else None, fontsize=9.5)
    _save(fig, plt, path, theme)


# ----------------------------------------------------------------------------
# comparisons
# ----------------------------------------------------------------------------
def compare_slices(runs, ds, labels, key, theme, path, title, sub, eranges, zwin=(-2.5, 1.5)):
    """One field; a column per run: the x-z slice with z up (cold below)."""
    plt = vc.setup_mpl(theme)
    th = vc.THEMES[theme]
    fig = plt.figure(figsize=FIG)
    _title(fig, theme, title, sub)
    n = len(runs)
    top, bottom = 0.20, 0.13
    span = zwin[1] - zwin[0]
    ch = 1 - top - bottom
    cw = ch * H / span / W                          # 1 L wide
    gx = 0.012
    tot = n * cw + (n - 1) * gx
    if tot > 0.9:
        cw = (0.9 - (n - 1) * gx) / n
        ch = cw * W * span / H
        tot = 0.9
    x0 = 0.5 - tot / 2 + 0.01
    yb = bottom + (1 - top - bottom - ch) / 2
    same = key != "edot" or len({tuple(e) for e in eranges}) == 1     # one scale for every run
    for i, (r, d, lab) in enumerate(zip(runs, ds, labels)):
        x = x0 + i * (cw + gx)
        ax = fig.add_axes([x, yb, cw, ch])
        er = eranges[i] if key == "edot" else None
        slices.draw_strip(ax, d, key, r, theme, erange=er, half=max(-zwin[0], zwin[1]) + 0.1,
                          vertical=True)
        ax.set_ylim(*zwin)
        ax.set_xlim(r.x0, r.x1)
        if key == "vx" and "vplane" in d:
            import flowlines
            flowlines.plane_lines(ax, theme, r, d["vplane"], d["z"] - d["zmid"], zwin, transpose=True,
                                  scale=0.85)
        _noaxes(ax, theme)
        for s in ax.spines.values():
            s.set_visible(True)
            s.set_edgecolor(th["axis"])
            s.set_linewidth(0.5)
        fig.text(x + cw / 2, yb + ch + 0.012, lab, ha="center", va="bottom", fontsize=11.5,
                 fontweight="semibold", color=th["ink"])
        if key == "edot" and not same:
            compose.add_cbar(fig, [x + 0.08 * cw, yb - 0.058, 0.84 * cw, 0.011], key, theme, er,
                             label="", fontsize=8, sparse=True)
    if same:
        w = 0.42 if key == "edot" else 0.3
        _cbar_h(fig, [0.5 - w / 2, 0.035, w, 0.014], key, theme, eranges[0] if key == "edot" else None,
                fontsize=10, max_ticks=9)
    else:
        f = vc.FIELDS["edot"]
        fig.text(0.5, 0.008, f"{f.name}  {f.symbol} [{f.unit}]",
                 ha="center", va="bottom", fontsize=10, color=th["ink"])
    fig.text(x0 - 0.01, yb, r"cold", ha="right", va="bottom", fontsize=10, color=th["ink2"])
    fig.text(x0 - 0.01, yb + ch, r"hot", ha="right", va="top", fontsize=10, color=th["ink2"])
    fig.text(x0 - 0.01, yb + ch * (-zwin[0]) / span, r"$z_\mathrm{mid}$ $-$", ha="right", va="center",
             fontsize=10, color=th["ink2"])
    _save(fig, plt, path, theme)


def compare_volumes(renders, labels, look, theme, path, title, sub, eranges=None):
    """One look; standing boxes side by side, one camera."""
    plt = vc.setup_mpl(theme)
    th = vc.THEMES[theme]
    fig = plt.figure(figsize=FIG)
    _title(fig, theme, title, sub)
    n = len(renders)
    top, bottom = 0.175, 0.12
    ph = 1 - top - bottom
    h0, w0 = renders[0].shape[:2]
    pw = ph * H * (w0 / h0) / W
    tot = n * pw
    if tot > 0.96:
        pw = 0.96 / n
        ph = pw * W * (h0 / w0) / H
        tot = 0.96
    x0 = 0.5 - tot / 2
    yb = bottom + (1 - top - bottom - ph) / 2
    emis = look in ("edot", "glow")
    same = not emis or eranges is None or len({tuple(e) for e in eranges}) == 1
    for i, (rgb, lab) in enumerate(zip(renders, labels)):
        x = x0 + i * pw
        ax = fig.add_axes([x, yb, pw, ph])
        ax.imshow(_resize(rgb, int(pw * W * 2), int(ph * H * 2)), interpolation="lanczos", aspect="auto")
        _noaxes(ax, theme)
        fig.text(x + pw / 2, yb + ph + 0.008, lab, ha="center", va="bottom", fontsize=11.5,
                 fontweight="semibold", color=th["ink"])
        if emis and not same:
            compose.add_cbar(fig, [x + 0.12 * pw, yb - 0.052, 0.76 * pw, 0.011], "edot", theme, eranges[i],
                             label="", fontsize=8, sparse=True)
    if same:
        w = 0.42 if emis else 0.3
        _cbar_h(fig, [0.5 - w / 2, 0.035, w, 0.014], "edot" if emis else look, theme,
                eranges[0] if emis else None, fontsize=10, max_ticks=9)
    else:
        f = vc.FIELDS["edot"]
        fig.text(0.5, 0.008, f"{f.name}  {f.symbol} [{f.unit}]",
                 ha="center", va="bottom", fontsize=10, color=th["ink"])
    _save(fig, plt, path, theme)
