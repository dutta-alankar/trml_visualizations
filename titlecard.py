#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""The title card that opens every movie, and its turn into the first frame.

For movie.CARD_S (0.8 s) the frame shows the banner, which spans the whole
frame: a veil over all of it (the movie's first frame, blurred and dimmed,
shows faintly through), two gold double rules running edge to edge across
the full width, and between them, at the centre of the frame, the title
(vis_common.TITLE) on one line, a small ornament and the simulation
parameters in a slightly smaller font.  Then, over movie.TURN_S (0.5 s), the
banner fades out while the first frame comes into focus and to full
brightness; the turn ends on the first frame itself, and the movie plays on
from there.
"""

import functools

import numpy as np
from PIL import Image, ImageFilter

import vis_common as vc
import compose
import movie as mv

ACCENT = {"dark": "#d8b56d", "light": "#9a7330"}           # the gold of the rules and ornament
VEIL = {"dark": ("#0b0b0a", 0.72), "light": ("#ffffff", 0.80)}   # over the whole frame
RULE_Y = 150.0                                             # the rules, above and below the centre [px]
BLUR_PX = 26.0                                             # blur of the first frame behind the card
DIM = 0.42                                                 # how much of it shows (towards bg colour)


def _smooth(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3.0 - 2.0 * x)


def _fit(fig, txt, max_w_px):
    """Shrink a text until it is at most max_w_px wide."""
    r = fig.canvas.get_renderer()
    w = txt.get_window_extent(r).width
    if w > max_w_px:
        txt.set_fontsize(txt.get_fontsize() * max_w_px / w)


@functools.lru_cache(maxsize=64)
def card_layer(theme, params, W=1920, H=1080):
    """The banner as a straight-alpha RGBA float layer (W x H)."""
    from matplotlib.colors import to_rgb
    plt, fig = compose._fig(W, H, theme)
    th = vc.THEMES[theme]
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_axis_off()
    ax.set_xlim(0, W)
    ax.set_ylim(0, H)
    gold = np.array(to_rgb(ACCENT[theme]))
    import matplotlib.patches as mpatches
    yc = 0.5 * H
    col, a_veil = VEIL[theme]
    ax.add_patch(mpatches.Rectangle((0, 0), W, H, fc=to_rgb(col), alpha=a_veil, ec="none", zorder=1))
    # gold double rules from edge to edge: a firm line, a hairline just outside it
    for s in (-1.0, 1.0):
        y = yc + s * RULE_Y
        ax.plot([0, W], [y, y], color=ACCENT[theme], lw=1.5, solid_capstyle="butt", zorder=2)
        ax.plot([0, W], [y + s * 7, y + s * 7], color=ACCENT[theme], lw=0.6, alpha=0.8,
                solid_capstyle="butt", zorder=2)
    # the title, one line
    t1 = fig.text(0.5, (yc + 50) / H, vc.TITLE, ha="center", va="center", fontsize=52,
                  fontweight="semibold", color=th["ink"], zorder=5)
    # the ornament: two short gold rules fading outwards and a diamond
    yo = yc - 12
    half, gap = 170.0, 16.0
    xs = np.linspace(0.0, 1.0, 256)
    fade = (1.0 - xs) ** 1.5
    seg = np.zeros((1, 256, 4), np.float32)
    seg[..., :3] = gold
    seg[..., 3] = fade
    ax.imshow(seg, extent=(W / 2 + gap, W / 2 + gap + half, yo - 0.9, yo + 0.9), aspect="auto",
              interpolation="bilinear", zorder=3)
    ax.imshow(seg[:, ::-1], extent=(W / 2 - gap - half, W / 2 - gap, yo - 0.9, yo + 0.9), aspect="auto",
              interpolation="bilinear", zorder=3)
    ax.plot([W / 2], [yo], marker="D", ms=7.5, color=ACCENT[theme], mec="none", zorder=4)
    # the parameters, a slightly smaller font
    t2 = fig.text(0.5, (yc - 70) / H, params, ha="center", va="center", fontsize=37,
                  color=th["ink2"] if theme == "dark" else th["ink"], zorder=5)
    fig.canvas.draw()
    _fit(fig, t1, 0.90 * W)
    _fit(fig, t2, 0.86 * W)
    return compose._to_layer(fig, plt)


class Intro:
    """The opening frames of a movie whose first frame is `first` (H x W x 3
    uint8): movie.N_CARD of the card, then the turn (movie.N_TURN - 1 frames;
    the first frame itself completes it).  frame(k) for 0 <= k < len(self)."""

    def __init__(self, first, theme, params):
        self.first = np.asarray(first)[..., :3]
        H, W = self.first.shape[:2]
        self.theme = theme
        self.layer = card_layer(theme, params, W, H)
        self.f0 = self.first.astype(np.float32) / 255.0
        self._card = None

    def __len__(self):
        return mv.N_OPEN

    def _behind(self, e):
        """The first frame at focus e (0: blurred and dimmed, 1: itself)."""
        r = BLUR_PX * (1.0 - e)
        if r > 0.35:
            img = np.asarray(Image.fromarray(self.first).filter(ImageFilter.GaussianBlur(r)),
                             np.float32) / 255.0
        else:
            img = self.f0
        k = DIM + (1.0 - DIM) * e
        return img * k if self.theme == "dark" else 1.0 - (1.0 - img) * k

    def frame(self, k):
        if k < mv.N_CARD:
            if self._card is None:
                out = compose.apply_layer(self._behind(0.0), self.layer)
                self._card = (np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8)
            return self._card
        j = k - mv.N_CARD + 1                     # 1 .. N_TURN - 1
        e = _smooth(j / mv.N_TURN)
        banner = 1.0 - _smooth(j / (0.6 * mv.N_TURN))   # the banner is gone after 60 % of the turn
        out = compose.apply_layer(self._behind(e), self.layer, banner)
        return (np.clip(out, 0, 1) * 255 + 0.5).astype(np.uint8)
