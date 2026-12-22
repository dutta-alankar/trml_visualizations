#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""index.html: a contact sheet of everything in this directory (3D movies,
comparisons, every run's stills and slice movie), with a dark/light switch
that shows the matching variant of each image and movie.  Relative links,
so it works from a copy of the folder (open index.html in a browser).
Thumbnails (JPEG, 384 px wide) are written to thumbs/.  Rerun any time:

  python make_index.py
"""

import html
import os
import sys

THIS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, THIS)

THUMB_W = 384


def thumb(path):
    """thumbs/<relpath>.jpg of an image (made if missing or stale)."""
    from PIL import Image
    rel = os.path.relpath(path, THIS)
    out = os.path.join(THIS, "thumbs", rel.replace(os.sep, "__")[:-4] + ".jpg")
    if not os.path.exists(out) or os.path.getmtime(out) < os.path.getmtime(path):
        os.makedirs(os.path.dirname(out), exist_ok=True)
        im = Image.open(path).convert("RGB")
        im.thumbnail((THUMB_W, THUMB_W), Image.LANCZOS)
        im.save(out, quality=85)
    return os.path.relpath(out, THIS)


def rel(p):
    return html.escape(os.path.relpath(p, THIS))


def themed_img(stem, label):
    """An image with a dark and a light variant: <stem>_dark.png / _light.png."""
    cells = []
    for th in ("dark", "light"):
        p = f"{stem}_{th}.png"
        if os.path.exists(p):
            cells.append(f'<a class="v-{th}" href="{rel(p)}"><img loading="lazy" src="{html.escape(thumb(p))}" '
                         f'alt="{html.escape(label)}"></a>')
    if not cells:
        return ""
    return f'<figure>{"".join(cells)}<figcaption>{html.escape(label)}</figcaption></figure>'


def themed_video(stem, label, show=True):
    cells = []
    for th in ("dark", "light"):
        p = f"{stem}_{th}.mp4"
        if os.path.exists(p):
            if show:
                cells.append(f'<video class="v-{th}" src="{rel(p)}" controls preload="none" muted loop '
                             f'playsinline></video>')
            else:
                cells.append(f'<a class="v-{th}" href="{rel(p)}">{html.escape(label)}</a>')
    if not cells:
        return ""
    if show:
        return f'<figure class="mov">{"".join(cells)}<figcaption>{html.escape(label)}</figcaption></figure>'
    return f'<span class="lnk">{"".join(cells)}</span>'


CSS = """
:root { --bg:#1a1a19; --ink:#f0efec; --ink2:#c3c2b7; --card:#242423; --line:#3a3a38; }
body.light { --bg:#fcfcfb; --ink:#0b0b0b; --ink2:#52514e; --card:#f1f0ec; --line:#d9d8d2; }
body { background:var(--bg); color:var(--ink); font-family:"Open Sans",system-ui,sans-serif; margin:0 2rem 3rem; }
h1 { font-weight:600; margin:1.4rem 0 .2rem; } h2 { font-weight:600; margin:2rem 0 .4rem; border-bottom:1px solid var(--line); }
h3 { font-weight:600; margin:1.2rem 0 .3rem; font-size:1.05rem; }
p, li { color:var(--ink2); max-width:70rem; }
.bar { position:sticky; top:0; background:var(--bg); padding:.6rem 0; z-index:2; border-bottom:1px solid var(--line); }
button { background:var(--card); color:var(--ink); border:1px solid var(--line); padding:.3rem .8rem; border-radius:.4rem; cursor:pointer; }
.grid { display:flex; flex-wrap:wrap; gap:.8rem; }
figure { margin:0; background:var(--card); padding:.4rem; border-radius:.5rem; }
figure img { width:384px; display:block; border-radius:.3rem; }
figure.mov video { width:480px; display:block; border-radius:.3rem; }
figcaption { font-size:.82rem; color:var(--ink2); padding-top:.25rem; max-width:480px; }
.lnk a { margin-right:.7rem; font-size:.85rem; }
a { color:var(--ink); }
table { border-collapse:collapse; font-size:.85rem; } td, th { padding:.25rem .6rem; border-bottom:1px solid var(--line); text-align:left; }
body.dark .v-light, body.light .v-dark { display:none; }
"""
JS = """
function setTheme(t){ document.body.className=t; localStorage.setItem('trmlTheme', t); }
setTheme(localStorage.getItem('trmlTheme') || 'dark');
"""


def main():
    import vis_common as vc
    import compare_sets
    out = []
    out.append(f"<!DOCTYPE html><html><head><meta charset='utf-8'><title>TRML visualizations</title>"
               f"<style>{CSS}</style></head><body class='dark'>")
    out.append("<div class='bar'><b>TRML visualizations</b> &nbsp; theme: "
               "<button onclick=\"setTheme('dark')\">dark</button> "
               "<button onclick=\"setTheme('light')\">light</button> &nbsp; "
               "<a href='#movies3d'>3D movies</a> · <a href='#compare'>comparisons</a> · "
               "<a href='#runs'>every run</a> · <a href='README.md'>README</a></div>")
    out.append("<h1>Turbulent radiative mixing layers</h1><p>Slices and volume renderings of the "
               "double-anchored no-floor runs of <code>trml_analysis_runs.md</code>: temperature, pressure "
               "p/k<sub>B</sub> [K cm<sup>-3</sup>], the passive scalar, the shear velocity "
               "v<sub>x</sub>/c<sub>s,hot</sub> and the cooling emissivity n<sub>H</sub><sup>2</sup>Λ; the "
               "velocity's streamlines run on the v<sub>x</sub> slices and as tubes in every 3D view. "
               "Every image and movie exists in a dark and a light variant; the "
               "buttons above switch between them. Every movie opens on a full-frame title card (0.8 s) that turns into "
               "its first frame (0.5 s), and plays at half the first version's pace; each also has a "
               "<b>zoom</b> variant over (z − z<sub>mid</sub>)/L from −1.8 to 1 (the 3D pairs, whose boxes already "
               "show less, excepted). See README.md for how each is made.</p>")
    # 3D movies
    out.append("<h2 id='movies3d'>3D movies</h2><p><b>cycle</b>: the primary field plays with the camera moving; "
               "at t = 2, 5 and 10 t<sub>cc</sub> it pauses and cycles through the other fields, each with its "
               "own camera move, then resumes. <b>solo</b>: one field throughout. <b>fields</b>: the five fields "
               "at once (three over two) under one camera.</p>")
    import make_movies3d as mm
    for kind, reg in (("pairs", mm.PAIRS), ("single", mm.SINGLES)):
        for name in mm.ORDER:
            if name not in reg:
                continue
            d = os.path.join(THIS, "movies3d", kind, name)
            if not os.path.isdir(d):
                continue
            out.append(f"<h3>{html.escape(name)}</h3><div class='grid'>")
            for f in ("T", "P", "tracer", "vx", "edot"):
                out.append(themed_video(os.path.join(d, f"{name}_cycle_{f}"), f"cycle, primary {f}"))
            if kind == "single":
                out.append(themed_video(os.path.join(d, f"{name}_fields"), "fields: all five"))
            out.append("</div><p>solo: " + " ".join(
                themed_video(os.path.join(d, f"{name}_solo_{f}"), f, show=False) for f in ("T", "P", "tracer", "vx", "edot"))
                + "</p>")
            zoom = [themed_video(os.path.join(d, f"{name}_{k}_{f}_zoom"), f"{k} {f}", show=False)
                    for k in ("cycle", "solo") for f in ("T", "P", "tracer", "vx", "edot")]
            if kind == "single":
                zoom.append(themed_video(os.path.join(d, f"{name}_fields_zoom"), "fields", show=False))
            if any(zoom):
                out.append("<p>zoom: " + " ".join(zoom) + "</p>")
    # comparisons
    out.append("<h2 id='compare'>Comparisons</h2><p>Runs differing in one parameter, side by side at "
               "t = 10 t<sub>cc</sub> (stills) and over the whole run (slice movies).</p>")
    sets = compare_sets.comparison_sets()
    for group in ("da", "kappa", "shear", "resolution"):
        names = [n for n in sets if sets[n]["group"] == group]
        out.append(f"<h3>{group}</h3>")
        for n in names:
            d = os.path.join(THIS, "compare", group, n)
            if not os.path.isdir(d):
                continue
            out.append(f"<p><b>{html.escape(n)}</b>: " + ", ".join(r.tag for r in sets[n]["runs"]) + "</p>"
                       "<div class='grid'>")
            for lk in ("T", "P", "tracer", "vx", "edot", "glow"):
                out.append(themed_img(os.path.join(d, f"vol_{lk}"), f"3D: {lk}"))
            for f in ("T", "P", "tracer", "vx", "edot"):
                out.append(themed_img(os.path.join(d, f"slices_{f}"), f"slices: {f}"))
            out.append("</div><p>slice movies: " + " ".join(
                themed_video(os.path.join(d, f"slices_{f}"), f, show=False) for f in ("T", "P", "tracer", "vx", "edot"))
                + " &nbsp; zoom: " + " ".join(
                themed_video(os.path.join(d, f"slices_{f}_zoom"), f, show=False) for f in ("T", "P", "tracer", "vx", "edot"))
                + "</p>")
    # every run
    out.append("<h2 id='runs'>Every run</h2><p>Per run: the slice slide, the slice and 3D time series, the "
               "five fields in 3D, each look full frame, the slice movie and its zoom.</p>")
    runs, _ = vc.run_list()
    groups = {}
    for r in runs:
        groups.setdefault(os.path.relpath(os.path.dirname(r.outdir), THIS), []).append(r)
    for g in sorted(groups):
        rr = sorted(groups[g], key=lambda r: (r.kappa, r.Da, r.N, r.M))
        out.append(f"<h3>{html.escape(g)}</h3><div class='grid'>")
        for r in rr:
            stem = os.path.join(r.outdir, "vol_fields")
            fig = themed_img(stem, r.tag)
            links = []
            for name, lab in (("slice", "slice"), ("slices_timeseries", "slice series"),
                              ("vol_timeseries_T", "3D series T"), ("vol_timeseries_edot", "3D series ε"),
                              ("vol_T", "T"), ("vol_P", "P"), ("vol_tracer", "scalar"), ("vol_vx", "vx"),
                              ("vol_edot", "ε"),
                              ("vol_glow", "glow")):
                for th in ("dark", "light"):
                    p = os.path.join(r.outdir, f"{name}_{th}.png")
                    if os.path.exists(p):
                        links.append(f'<a class="v-{th}" href="{rel(p)}">{lab}</a>')
            for stem, lab in (("slices", "slice movie"), ("slices_zoom", "zoom")):
                for th in ("dark", "light"):
                    p = os.path.join(r.outdir, f"{stem}_{th}.mp4")
                    if os.path.exists(p):
                        links.append(f'<a class="v-{th}" href="{rel(p)}">{lab}</a>')
            if fig or links:
                out.append(fig.replace("</figure>", f"<figcaption class='lnk'>{' '.join(links)}</figcaption></figure>")
                           if fig else f"<figure><figcaption>{r.tag}: {' '.join(links)}</figcaption></figure>")
        out.append("</div>")
    out.append(f"<script>{JS}</script></body></html>")
    with open(os.path.join(THIS, "index.html"), "w") as f:
        f.write("\n".join(out))
    print("wrote", os.path.join(THIS, "index.html"))


if __name__ == "__main__":
    main()
