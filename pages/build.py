#!/usr/bin/env python3
"""Build the GitHub Pages site: README.md as one HTML page, with the example movies playing.

Each preview block of the README (a <picture> with dark and light WebP previews, followed by
its "Full movie:" line) becomes a pair of <video> players, one per theme; the page shows
the one that matches the reader's colour scheme, or the theme picked with the button.
The movies and previews are copied next to the page, so the site serves them itself.

    python pages/build.py --root <checkout of main> [--out _site]

This file lives on the `webpage` branch, apart from the visualization code on `main`; the
README and examples/ are read from a checkout of main (--root).  Needs the Python package
`markdown` (pip install markdown), and the real movies in examples/ (git lfs pull), not
LFS pointer files.  .github/workflows/pages.yml on main runs this on every push to main
and publishes the result.
"""
import argparse
import html
import os
import re
import shutil

import markdown

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = None  # the checkout of main, set by --root
REPO = "https://github.com/dutta-alankar/trml_visualizations"

BLOCK = re.compile(
    r"<picture>\s*<source[^>]*dark\)\"\s+srcset=\"(?P<dprev>[^\"]+)\">\s*"
    r"<source[^>]*light\)\"\s+srcset=\"(?P<lprev>[^\"]+)\">\s*"
    r"<img alt=\"(?P<alt>[^\"]*)\"[^>]*>\s*</picture>\s*"
    r"Full movie: \[dark theme\]\((?P<dmov>[^)]+)\) · \[light theme\]\((?P<lmov>[^)]+)\)[^\n]*\n")


def players(m):
    alt = html.escape(m["alt"], quote=True)
    out = ['<figure class="movie">']
    for theme, mov, prev in (("dark", m["dmov"], m["dprev"]), ("light", m["lmov"], m["lprev"])):
        out.append(f'  <video class="only-{theme}" controls loop muted playsinline preload="none" '
                   f'poster="{prev}" aria-label="{alt} ({theme} theme)">'
                   f'<source src="{mov}" type="video/mp4"></video>')
    out.append(f'  <figcaption>Download: <a href="{m["dmov"]}">dark theme</a> · '
               f'<a href="{m["lmov"]}">light theme</a> (MP4, 1920×1080, 30 fps)</figcaption>')
    out.append("</figure>\n")
    return "\n".join(out)


def relink(md):
    """Links to repository files point at GitHub; links into examples/ stay on the site."""
    def fix(m):
        text, url = m.group(1), m.group(2)
        if re.match(r"(https?:|mailto:|#)", url) or url.startswith("examples/"):
            if url == "examples":
                url = f"{REPO}/tree/main/examples"
            return f"[{text}]({url})"
        kind = "blob" if os.path.isfile(os.path.join(ROOT, url)) else "tree"
        return f"[{text}]({REPO}/{kind}/main/{url})"
    return re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", fix, md)


PAGE = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<link rel="stylesheet" href="style.css">
<script>
  (function () {{
    var t = localStorage.getItem("theme");
    if (t) document.documentElement.setAttribute("data-theme", t);
  }})();
</script>
</head>
<body>
<header class="bar">
  <a class="repo" href="{repo}">{repo_name}</a>
  <button id="theme" type="button" title="Switch between the dark and light theme">Theme</button>
</header>
<main>
{body}
</main>
<footer>Built from <a href="{repo}/blob/main/README.md">README.md</a> of <a href="{repo}">{repo_name}</a>.</footer>
<script src="theme.js"></script>
</body>
</html>
"""


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--root", required=True, help="checkout of main: README.md and examples/")
    p.add_argument("--out", default="_site")
    a = p.parse_args()
    global ROOT
    ROOT = os.path.abspath(a.root)

    md = open(os.path.join(ROOT, "README.md"), encoding="utf-8").read()
    md, n = BLOCK.subn(lambda m: players(m) + "\n", md)
    md = md.replace("The animations below are previews (the whole movie, sped up and at reduced size); "
                    "follow the links for the full-resolution MP4s (1920×1080, 30 fps). Each preview "
                    "follows your browser's colour scheme: dark theme in dark mode, light theme in light mode.",
                    "Each movie below plays in the theme that matches your browser's colour scheme; the "
                    "Theme button at the top switches it.")
    md = relink(md)
    body = markdown.markdown(md, extensions=["tables", "fenced_code", "toc", "sane_lists"],
                             output_format="html5")
    title = re.search(r"^# (.+)$", md, re.M).group(1)

    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.out, "index.html"), "w", encoding="utf-8") as f:
        f.write(PAGE.format(title=html.escape(title), body=body, repo=REPO,
                            repo_name="dutta-alankar/trml_visualizations"))
    for name in ("style.css", "theme.js"):
        shutil.copy2(os.path.join(HERE, name), os.path.join(a.out, name))
    dst = os.path.join(a.out, "examples")
    if os.path.exists(dst):
        shutil.rmtree(dst)
    shutil.copytree(os.path.join(ROOT, "examples"), dst)
    for fn in os.listdir(dst):
        if fn.endswith(".mp4") and os.path.getsize(os.path.join(dst, fn)) < 1000:
            raise SystemExit(f"examples/{fn} is an LFS pointer, not the movie: run git lfs pull")
    open(os.path.join(a.out, ".nojekyll"), "w").close()
    print(f"{a.out}/index.html: {n} movies")


if __name__ == "__main__":
    main()
