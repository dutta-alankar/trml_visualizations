# trml_visualizations: web page

This branch holds only the sources of the project's web page,
https://dutta-alankar.github.io/trml_visualizations/ : the visualization code, its README and
the example movies are on the `main` branch.

- `pages/build.py` turns `README.md` of `main` into one HTML page in which each example movie is
  a video player (dark and light theme, chosen by the reader's colour scheme or the Theme button).
- `pages/style.css`, `pages/theme.js`: the page's look and the Theme button.

The workflow `.github/workflows/pages.yml` on `main` clones `main` and this branch, fetches the
movies (Git LFS), runs

    python pages/build.py --root <checkout of main> --out _site

and deploys `_site/` to GitHub Pages. It runs on every push to `main` that changes the README or
`examples/`. After a change here, start it by hand: Actions → Pages → Run workflow.
