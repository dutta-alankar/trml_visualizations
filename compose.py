#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Putting frames together: the 3D renderings of one or two boxes on the
theme's background, their outlines and hot/cold end labels, and the slide
furniture (titles, colour bars, time, the pause badge).

Static furniture is drawn once per (theme, field, layout) with matplotlib on
a transparent layer; what changes from frame to frame (time, pause badge, the
end labels that follow the camera) is drawn with PIL in Open Sans.
"""

import functools
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFont

import vis_common as vc
import styles
import vr


# ----------------------------------------------------------------------------
# fonts and colours
# ----------------------------------------------------------------------------
@functools.lru_cache(maxsize=64)
def font(size, weight="regular"):
    from matplotlib import font_manager as fm
    path = fm.findfont(fm.FontProperties(family="Open Sans", weight=weight))
    return ImageFont.truetype(path, size)


def rgb255(c):
    from matplotlib.colors import to_rgb
    return tuple(int(round(255 * v)) for v in to_rgb(c))


def text(draw, xy, s, size, theme, weight="regular", anchor="la", color=None, shadow=True):
    th = vc.THEMES[theme]
    col = rgb255(color or th["ink"])
    f = font(size, weight)
    if shadow:
        sh = (0, 0, 0) if theme == "dark" else (255, 255, 255)
        for dx, dy in ((1, 1), (-1, 1), (1, -1), (-1, -1), (0, 2)):
            draw.text((xy[0] + dx, xy[1] + dy), s, font=f, fill=sh + (110,), anchor=anchor)
    draw.text(xy, s, font=f, fill=col + (255,), anchor=anchor)


def time_label(draw, xy_right, t_tcc, size, theme):
    """'t = 3.45 t_cc' with its right edge at xy_right (the subscript drawn small)."""
    f, fs = font(size), font(int(size * 0.62))
    main = f"t = {t_tcc:.2f} t"
    wcc = draw.textlength("cc", font=fs)
    x, y = xy_right
    text(draw, (x - wcc - 1, y), main, size, theme, anchor="rm")
    text(draw, (x - wcc, y + size * 0.22), "cc", int(size * 0.62), theme, anchor="lm")


@functools.lru_cache(maxsize=4096)
def sprite(s, size, theme, weight="regular", color=None, shadow=True):
    """Text as a straight-alpha RGBA float array (cached), with a soft shadow."""
    th = vc.THEMES[theme]
    f = font(size, weight)
    l, t, r, b = f.getbbox(s)
    pad = 4
    w, h = int(r - min(l, 0)) + 2 * pad, int(b - min(t, 0)) + 2 * pad
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    dr = ImageDraw.Draw(im)
    x, y = pad - min(l, 0), pad - min(t, 0)
    if shadow:
        sh = (0, 0, 0) if theme == "dark" else (255, 255, 255)
        for dx, dy in ((1, 1), (-1, 1), (1, -1), (-1, -1), (0, 2)):
            dr.text((x + dx, y + dy), s, font=f, fill=sh + (110,))
    dr.text((x, y), s, font=f, fill=rgb255(color or th["ink"]) + (255,))
    a = np.asarray(im, np.float32) / 255.0
    return a, (x, y), f.getbbox(s)


def blit_text(img, xy, s, size, theme, weight="regular", anchor="la", color=None, shadow=True):
    """Draw text on an RGB float image in place (anchor: l/m/r + a/m/b... as PIL, 2 letters)."""
    spr, (ox, oy), (l, t, r, b) = sprite(s, size, theme, weight, color, shadow)
    x, y = xy
    hx = {"l": l, "m": 0.5 * (l + r), "r": r}[anchor[0]]
    vy = {"a": t, "t": t, "m": 0.5 * (t + b), "b": b, "s": b}[anchor[1]]
    x0 = int(round(x - hx - ox))
    y0 = int(round(y - vy - oy))
    Hh, Ww = img.shape[:2]
    h, w = spr.shape[:2]
    xa, ya = max(0, x0), max(0, y0)
    xb, yb = min(Ww, x0 + w), min(Hh, y0 + h)
    if xb <= xa or yb <= ya:
        return img
    sp = spr[ya - y0:yb - y0, xa - x0:xb - x0]
    a = sp[..., 3:4]
    img[ya:yb, xa:xb] = img[ya:yb, xa:xb] * (1 - a) + sp[..., :3] * a
    return img


def blit_time(img, xy_right, t_tcc, size, theme):
    """'t = 3.45 t_cc' (subscript small) with its right edge at xy_right."""
    fs = int(size * 0.62)
    wcc = font(fs).getlength("cc")
    x, y = xy_right
    blit_text(img, (x - wcc - 1, y), f"t = {t_tcc:.2f} t", size, theme, anchor="rm")
    blit_text(img, (x - wcc, y + size * 0.22), "cc", fs, theme, anchor="lm")
    return img


def blit_pause(img, xy_right, theme, size=20):
    th = vc.THEMES[theme]
    col = np.array(rgb255(th["ink"]), np.float32) / 255.0
    w = font(size, "semibold").getlength("paused")
    x, y = xy_right
    blit_text(img, (x, y), "paused", size, theme, "semibold", anchor="rm")
    bh, bw, gap = int(size * 0.8), max(3, size // 5), max(3, size // 5)
    bx = int(x - w - 10 - 2 * bw - gap)
    for k in range(2):
        xx = bx + k * (bw + gap)
        img[int(y - bh / 2):int(y + bh / 2), xx:xx + bw] = col
    return img


def pause_badge(draw, xy, theme, size=20):
    """Two bars and the word 'paused', right-aligned at xy."""
    th = vc.THEMES[theme]
    col = rgb255(th["ink"])
    f = font(size, "semibold")
    w = draw.textlength("paused", font=f)
    x1, y = xy
    x0 = x1 - w
    draw.text((x0, y), "paused", font=f, fill=col + (235,), anchor="lm")
    bh, bw, gap = int(size * 0.8), max(3, size // 5), max(3, size // 5)
    bx = x0 - 10 - 2 * bw - gap
    for k in range(2):
        xx = bx + k * (bw + gap)
        draw.rectangle([xx, y - bh / 2, xx + bw, y + bh / 2], fill=col + (235,))


# ----------------------------------------------------------------------------
# static layers (matplotlib, transparent)
# ----------------------------------------------------------------------------
def _fig(W, H, theme, dpi=100):
    plt = vc.setup_mpl(theme)
    fig = plt.figure(figsize=(W / dpi, H / dpi), dpi=dpi)
    fig.patch.set_alpha(0.0)
    return plt, fig


def _to_layer(fig, plt):
    fig.canvas.draw()
    a = np.asarray(fig.canvas.buffer_rgba()).astype(np.float32) / 255.0
    plt.close(fig)
    return a


def field_range(key, erange=None):
    f = vc.FIELDS[key]
    if key == "edot":
        vmin, vmax = erange
        ticks, labels = vc.edot_ticks(vmin, vmax)
    else:
        vmin, vmax, ticks, labels = f.vmin, f.vmax, f.ticks, f.ticklabels
    return vmin, vmax, ticks, labels


def add_cbar(fig, rect, key, theme, erange=None, label=None, fontsize=13, orientation="horizontal",
             sparse=False, ticksize=None, bold=False, max_ticks=None):
    """A colour bar of a field.  sparse: label every other tick only (the rest
    become unlabelled minor ticks), for the small bars of side-by-side runs.
    ticksize: the tick labels' size (default 0.85 fontsize); bold: a semibold
    label, a firmer outline and longer ticks (the movies' bars).  max_ticks:
    go sparse when there are more ticks than this (the emissivity over the
    many decades of a set of runs)."""
    import matplotlib as mpl
    th = vc.THEMES[theme]
    vmin, vmax, ticks, labels = field_range(key, erange)
    cax = fig.add_axes(rect)
    sm = mpl.cm.ScalarMappable(norm=mpl.colors.Normalize(vmin, vmax), cmap=vc.cmap(theme, key))
    cb = fig.colorbar(sm, cax=cax, orientation=orientation)
    if (sparse or (max_ticks and len(ticks) > max_ticks)) and len(ticks) > 2:
        minor = list(ticks[1::2])
        ticks, labels = list(ticks[::2]), list(labels[::2])
        (cax.xaxis if orientation == "horizontal" else cax.yaxis).set_ticks(minor, minor=True)
    cb.set_ticks(ticks)
    cb.set_ticklabels(labels)
    cb.outline.set_edgecolor(th["ink2"] if bold else th["axis"])
    cb.outline.set_linewidth(1.1 if bold else 0.8)
    cax.tick_params(colors=th["ink2"], labelsize=ticksize or fontsize * 0.85, length=5 if bold else 3,
                    width=1.0 if bold else 0.8)
    if label is None:
        f = vc.FIELDS[key]
        label = f"{f.name}  {f.symbol}" + (f" [{f.unit}]" if f.unit else "")
    if orientation == "horizontal":
        cax.set_title(label, color=th["ink"], fontsize=fontsize, pad=7 if bold else 5,
                      fontweight="semibold" if bold else "normal")
    else:
        cb.set_label(label, color=th["ink"], fontsize=fontsize)
    cb.solids.set_rasterized(True)
    vc.inward_ticks(cb)
    return cb


LOOK_TITLE = {"T": "Temperature", "P": "Pressure", "tracer": "Passive scalar", "vx": "Velocity",
              "edot": "Cooling emissivity", "glow": "Where the layer radiates"}


def band_alpha(H, top=None, bottom=None, amax=0.85):
    """Per-row weights of the bands that fade a frame back to its background
    under the slide's text: `top` = (y_full, y_end) in px from the top,
    `bottom` likewise from the bottom (full to y_full, gone by y_end)."""
    y = np.arange(H, dtype=np.float32)
    a = np.zeros(H, np.float32)

    def ramp(d, full, end):
        x = np.clip((d - full) / max(1.0, end - full), 0.0, 1.0)
        return amax * (1.0 - x * x * (3.0 - 2.0 * x))
    if top:
        a = np.maximum(a, ramp(y, *top))
    if bottom:
        a = np.maximum(a, ramp(H - 1 - y, *bottom))
    return a


BANDS = {"single": dict(top=(118, 190), bottom=(96, 150)),
         "pair": dict(top=(150, 215), bottom=(92, 145))}


@functools.lru_cache(maxsize=256)
def layer_single(theme, look, run_label, erange=None, W=1920, H=1080, part="all"):
    """Furniture of a full-frame 3D still of one run (no explanatory notes).
    part: 'static' (the run label), 'field' (title, colour bar) or 'all'."""
    plt, fig = _fig(W, H, theme)
    th = vc.THEMES[theme]
    if part in ("all", "field"):
        fig.text(60 / W, 1 - 58 / H, LOOK_TITLE[look], fontsize=30, fontweight="semibold",
                 color=th["ink"], va="center")
        key = "edot" if look in ("edot", "glow") else look
        add_cbar(fig, [1290 / W, 52 / H, 560 / W, 16 / H], key, theme, erange, fontsize=15)
    if part in ("all", "static"):
        fig.text(60 / W, 1 - 102 / H, run_label, fontsize=17, color=th["ink2"], va="center")
    return _to_layer(fig, plt)


@functools.lru_cache(maxsize=256)
def layer_pair(theme, key, title_sub, labels, eranges, W=1920, H=1080, part="all"):
    """Furniture of two boxes side by side (each half of the frame).  part:
    'static' (subtitle, panel headers, divider, bands), 'field' (title, colour
    bars) or 'all'."""
    plt, fig = _fig(W, H, theme)
    th = vc.THEMES[theme]
    if part in ("all", "field"):
        fig.text(0.5, 1 - 46 / H, LOOK_TITLE[key], fontsize=30, fontweight="semibold",
                 color=th["ink"], ha="center", va="center")
    if part in ("all", "static"):
        fig.text(0.5, 1 - 86 / H, title_sub, fontsize=16, color=th["ink2"], ha="center", va="center")
    for i, lab in enumerate(labels):
        cx = (i + 0.5) / 2
        if part in ("all", "static"):
            fig.text(cx, 1 - 136 / H, lab, fontsize=24, fontweight="semibold", color=th["ink"],
                     ha="center", va="center")
        if part in ("all", "field"):
            er = eranges[i] if key == "edot" else None
            add_cbar(fig, [cx - 230 / W, 40 / H, 460 / W, 14 / H], key, theme, er, fontsize=13)
    if part in ("all", "static"):
        # a thin divider between the boxes
        fig.add_artist(plt.Line2D([0.5, 0.5], [0.12, 0.84], color=th["grid"], lw=1.2,
                                  transform=fig.transFigure))
    return _to_layer(fig, plt)


@functools.lru_cache(maxsize=16)
def layer_quad(theme, run_label, erange, W=1920, H=1080):
    """Furniture of the 2 x 2 movie of one run (the four fields, one camera):
    a field name and colour bar per quadrant, the run in a pill at the bottom
    centre and a pill at the centre for the time."""
    import matplotlib.patches as mpatches
    plt, fig = _fig(W, H, theme)
    th = vc.THEMES[theme]
    for q, key in enumerate(("T", "P", "tracer", "edot")):
        x0, y1 = (q % 2) * 0.5, 1.0 - (q // 2) * 0.5          # quadrant left, top
        fig.text(x0 + 24 / W, y1 - 30 / H, LOOK_TITLE[key], fontsize=19, fontweight="semibold",
                 color=th["ink"], va="center",
                 bbox=dict(boxstyle="round,pad=0.3,rounding_size=0.6", fc=th["bg"], ec="none", alpha=0.6))
        cx = x0 + 28 / W if q % 2 == 0 else x0 + 0.5 - 358 / W      # outer bottom corner
        add_cbar(fig, [cx, y1 - 0.5 + 40 / H, 330 / W, 10 / H], key, theme,
                 erange if key == "edot" else None, fontsize=11)
    # the dividers and the centre pill
    fig.add_artist(plt.Line2D([0.5, 0.5], [0.02, 0.98], color=th["grid"], lw=1.0, transform=fig.transFigure))
    fig.add_artist(plt.Line2D([0.02, 0.98], [0.5, 0.5], color=th["grid"], lw=1.0, transform=fig.transFigure))
    fig.add_artist(mpatches.FancyBboxPatch((0.5 - 105 / W, 0.5 - 22 / H), 210 / W, 44 / H,
                                           boxstyle="round,pad=0.0,rounding_size=0.012",
                                           fc=th["bg"], ec=th["grid"], lw=1.0, alpha=0.92,
                                           transform=fig.transFigure))
    fig.text(0.5, 14 / H, run_label, fontsize=14, color=th["ink2"], ha="center", va="bottom",
             bbox=dict(boxstyle="round,pad=0.35,rounding_size=0.6", fc=th["bg"], ec="none", alpha=0.75))
    return _to_layer(fig, plt)


# ----------------------------------------------------------------------------
# movie furniture (the stills keep layer_single above): no titles (the title
# card opens each movie), the time alone at the top centre, long colour bars
# along the bottom
# ----------------------------------------------------------------------------
MOVIE_BANDS = {"single": dict(top=(56, 108), bottom=(116, 176)),
               "pair": dict(top=(128, 186), bottom=(116, 176))}
MCB = dict(w=960, h=20, y=56, fontsize=19, ticksize=16)      # a movie's colour bar [px, pt]
TIME_PX = 40                                                 # the time label's size
TIME_Y = 48                                                  # its centre, from the top [px]


def _movie_cbar(fig, cx, key, theme, erange, W, H, w=None):
    w = w or MCB["w"]
    add_cbar(fig, [cx - 0.5 * w / W, MCB["y"] / H, w / W, MCB["h"] / H], key, theme, erange,
             fontsize=MCB["fontsize"], ticksize=MCB["ticksize"], bold=True, max_ticks=10)


@functools.lru_cache(maxsize=256)
def movie_layer_single(theme, look, erange=None, W=1920, H=1080):
    """A one-box movie's furniture: the field's colour bar, long, at the bottom centre."""
    plt, fig = _fig(W, H, theme)
    _movie_cbar(fig, 0.5, "edot" if look in ("edot", "glow") else look, theme, erange, W, H)
    return _to_layer(fig, plt)


@functools.lru_cache(maxsize=256)
def movie_layer_pair(theme, key, labels, eranges, W=1920, H=1080, part="all"):
    """Two boxes side by side: 'static' = the panel labels and the divider;
    'field' = one long colour bar under both boxes (the boxes share every
    field's scale; two bars only if given two emissivity scales)."""
    plt, fig = _fig(W, H, theme)
    th = vc.THEMES[theme]
    if part in ("all", "static"):
        for i, lab in enumerate(labels):
            fig.text((i + 0.5) / 2, 1 - 104 / H, lab, fontsize=25, fontweight="semibold", color=th["ink"],
                     ha="center", va="center")
        fig.add_artist(plt.Line2D([0.5, 0.5], [0.175, 0.85], color=th["grid"], lw=1.2,
                                  transform=fig.transFigure))
    if part in ("all", "field"):
        if key != "edot" or len(set(eranges)) == 1:
            _movie_cbar(fig, 0.5, key, theme, eranges[0] if key == "edot" else None, W, H)
        else:
            for i, er in enumerate(eranges):
                _movie_cbar(fig, (i + 0.5) / 2, key, theme, er, W, H, w=620)
    return _to_layer(fig, plt)


# the five-field movie of one run: three panels over two, each FIELD_PANEL px
FIELD_PANEL = (640, 540)
FIELD_RECTS = ((0, 0), (640, 0), (1280, 0), (320, 540), (960, 540))      # top-left corners [px]


@functools.lru_cache(maxsize=16)
def movie_layer_fields(theme, erange, W=1920, H=1080):
    """The five-field movie of one run (T, p, passive scalar, v_x / c_s,hot,
    emissivity; three over two): each panel's colour bar, labelled with its
    field, along the panel's bottom; the dividers and a pill at the top
    centre for the time."""
    import matplotlib.patches as mpatches
    plt, fig = _fig(W, H, theme)
    th = vc.THEMES[theme]
    pw, ph = FIELD_PANEL
    cw = 440
    for key, (x0, y0) in zip(vc.FIELD_ORDER, FIELD_RECTS):
        cx = (x0 + 0.5 * pw) / W
        yb = 1.0 - (y0 + ph) / H                             # the panel's bottom
        add_cbar(fig, [cx - 0.5 * cw / W, yb + 40 / H, cw / W, 13 / H], key, theme,
                 erange if key == "edot" else None, fontsize=14, ticksize=12, bold=True)
    for x in (640, 1280):                                    # between the top three
        fig.add_artist(plt.Line2D([x / W, x / W], [0.5, 1 - 20 / H], color=th["grid"], lw=1.0,
                                  transform=fig.transFigure))
    fig.add_artist(plt.Line2D([960 / W, 960 / W], [20 / H, 0.5], color=th["grid"], lw=1.0,
                              transform=fig.transFigure))       # between the bottom two
    fig.add_artist(plt.Line2D([20 / W, 1 - 20 / W], [0.5, 0.5], color=th["grid"], lw=1.0,
                              transform=fig.transFigure))
    pw_, ph_ = 330, 60
    fig.add_artist(mpatches.FancyBboxPatch((0.5 - 0.5 * pw_ / W, 1 - (TIME_Y + 0.5 * ph_) / H), pw_ / W, ph_ / H,
                                           boxstyle="round,pad=0.0,rounding_size=0.014",
                                           fc=th["bg"], ec=th["grid"], lw=1.0, alpha=0.92,
                                           transform=fig.transFigure))
    return _to_layer(fig, plt)


@functools.lru_cache(maxsize=8)
def _time_ref_width(size):
    """Width of 't = 0.00 t_cc' (the clock is laid out from it, so that it does
    not shift as its digits change)."""
    fs = int(size * 0.62)
    return font(size).getlength("t = 0.00 t") + 1 + font(fs).getlength("cc")


def blit_time_centre(img, cx, cy, t_tcc, theme, size=TIME_PX, paused=False):
    """'t = 3.45 t_cc' centred on (cx, cy) as laid out for 0.00 (wider from
    t = 10 on), with two pause bars after it while the play is paused."""
    fs = int(size * 0.62)
    x0 = cx - 0.5 * _time_ref_width(size)
    main = f"t = {t_tcc:.2f} t"
    wm = font(size).getlength(main)
    blit_text(img, (x0, cy), main, size, theme, anchor="lm")
    blit_text(img, (x0 + wm + 1, cy + size * 0.22), "cc", fs, theme, anchor="lm")
    if paused:
        th = vc.THEMES[theme]
        col = np.array(rgb255(th["ink"]), np.float32) / 255.0
        xe = x0 + wm + 1 + font(fs).getlength("cc") + 0.5 * size
        bh, bw, gap = int(size * 0.62), max(4, size // 7), max(4, size // 7)
        for k in range(2):
            xx = int(round(xe + k * (bw + gap)))
            img[int(cy - bh / 2):int(cy + bh / 2), xx:xx + bw] = col
    return img


def apply_layer(rgb, layer, opacity=1.0):
    a = layer[..., 3:4] * opacity
    return rgb * (1.0 - a) + layer[..., :3] * a


# ----------------------------------------------------------------------------
# one box rendered into a panel
# ----------------------------------------------------------------------------
def pose_camera(run, zmid, view, W, H, az, el, zoom, roll, fill=None, offset=(0.0, 0.0)):
    """Camera of `view` at (az, el), framed at zoom 1 (filling `fill` of the
    panel, centred plus `offset`) and moved in by `zoom` towards the layer
    centre (x, y mid-box, z = z_mid)."""
    v = styles.VIEWS[view]
    lo = np.array([run.x0, run.y0, zmid + v["z"][0]])
    hi = np.array([run.x1, run.y1, zmid + v["z"][1]])
    vd = vr.direction(az, el, v["up"])
    cam = vr.framed_view(lo, hi, vd, v["up"], v["fov"], W, H, roll_deg=roll,
                         fill=v["fill"] if fill is None else fill, offset=offset)
    if abs(zoom - 1.0) > 1e-6:
        centre = np.array([0.5 * (run.x0 + run.x1), 0.5 * (run.y0 + run.y1), zmid])
        tgt = cam.target + (1.0 - 1.0 / zoom) * (centre - cam.target)
        pos = tgt + (cam.pos - cam.target) / zoom
        cam = vr.Camera(pos, tgt, v["up"], v["fov"], W, H, roll)
    return cam, lo, hi


def end_labels(img_rgb, cam, lo, hi, theme, size=22, avoid=(30, 30)):
    """'hot' and 'cold' just inside the box's end faces, when they are in view
    and clear of `avoid` = (px from the top, px from the bottom), the bands
    the slide's text sits on."""
    H, W = img_rgb.shape[:2]
    out = np.array(img_rgb, np.float32, copy=True)
    mid = 0.5 * (lo + hi)
    span = hi[2] - lo[2]
    for zz, lab in ((hi[2] - 0.07 * span, "hot  10\u2076 K"), (lo[2] + 0.07 * span, "cold  10\u2074 K")):
        p = np.array([mid[0], mid[1], zz])
        px, depth = cam.project(p[None])
        c, r = px[0]
        if depth[0] > 0 and 40 < c < W - 40 and avoid[0] < r < H - avoid[1]:
            blit_text(out, (c, r), lab, size, theme, "semibold", anchor="mm",
                      color=vc.THEMES[theme]["ink2"])
    return out


def render_box(look, run, d, s, theme, view, W, H, pose, erange, ssaa=1, step=0.45,
               bg=None, labels=True, outline=True, fill=None):
    """One run's box in a W x H panel: rendering over the background, the box
    outline and its end labels.  Returns RGB float32."""
    az, el, zoom, roll = pose
    cam, lo, hi = pose_camera(run, d["zmid_box"], view, W, H, az, el, zoom, roll, fill)
    img = styles.render_look(look, run, d, s, theme, cam, lo, hi, erange, ssaa=ssaa, step=step)
    rgb = vr.over(img, vc.vr_background(theme, H, W) if bg is None else bg)
    if outline:
        rgb = styles.draw_outline(rgb, lo, hi, cam, theme, width=1.4, alpha=0.5)
    if labels:
        rgb = end_labels(rgb, cam, lo, hi, theme, size=max(16, int(H / 50)))
    return rgb
