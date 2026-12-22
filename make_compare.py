#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Comparison products of the sets in compare_sets.py (runs differing in Da,
kappa, shear Mach number or resolution), dark and light theme:

  slices_<field>_<theme>.png   the x-z slices (y = L/2) side by side, z up, t = 10 t_cc
                               (field: T, P, tracer, vx = v_x / c_s,hot with the
                               streamlines of the in-plane flow, edot)
  vol_<look>_<theme>.png       the boxes standing side by side, one camera, t = 10 t_cc
                               (T, P, tracer, vx, edot from above the hot side's edge;
                               glow from below, where the cold-gas surface radiates),
                               with the velocity's streamlines as tubes
  slices_<field>_<theme>.mp4   the slices side by side over the whole run (gallery movie),
                               (z - z_mid)/L in [-2.5, 1.5]
  slices_<field>_zoom_<theme>.mp4   the same over [-1.8, 1]
  meta.json

into compare/<group>/<set>/.  Files that are up to date (vis_common.up_to_date)
are kept unless --overwrite.

  python make_compare.py --list
  python make_compare.py --set da_k0 --set res_k0_Da1465
  python make_compare.py --group shear --workers 3 --threads 6
  python make_compare.py --no-movies            # stills only
  python make_compare.py --shard 1/3             # the second of three parts (slurm array task)
"""

import argparse
import os
import sys
import time
import traceback

THIS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, THIS)

FIELDS = ("T", "P", "tracer", "vx", "edot")
LOOKS = ("T", "P", "tracer", "vx", "edot", "glow")


def outdir(cs, name):
    import vis_common as vc
    return os.path.join(vc.OUT, "compare", cs["group"], name)


def stills(name, cs, themes, overwrite, log=print):
    import numpy as np
    from matplotlib.colors import to_rgb
    import vis_common as vc
    import styles
    import vr
    import figures as fg

    od = outdir(cs, name)
    os.makedirs(od, exist_ok=True)
    want = [f"slices_{k}_{th}.png" for k in FIELDS for th in themes] + \
           [f"vol_{lk}_{th}.png" for lk in LOOKS for th in themes]
    todo = [w for w in want if overwrite or not vc.up_to_date(os.path.join(od, w), "compare_still")]
    if not todo:
        return "stills: skip"
    runs, labels = cs["runs"], cs["labels"]
    ds = [vc.read_window(r, r.dumps()[-1], half=3.6) for r in runs]
    # one emissivity scale for the whole set (vis_common.common_erange)
    er = [vc.common_erange([vc.edot_range(d["edot"]) for d in ds])] * len(ds)
    sc = [styles.scalars(d, e) for d, e in zip(ds, er)]
    import flowlines
    for r, d in zip(runs, ds):                   # the in-plane flow of the v_x slices' streamlines
        d["vplane"] = flowlines.read_plane(r, r.dumps()[-1], d["k0"], d["k1"])
    n = len(runs)
    sub = cs["sub"] + rf"$\quad t = {ds[0]['t_tcc']:.0f}\,t_\mathrm{{cc}}$"
    for th in themes:
        for k in FIELDS:
            p = os.path.join(od, f"slices_{k}_{th}.png")
            if overwrite or not vc.up_to_date(p, "compare_still"):
                fg.compare_slices(runs, ds, labels, k, th, p, f"{cs['title']}: {vc.FIELDS[k].name.lower()}",
                                  sub, er)
        # standing boxes, one camera: render size from the column width
        ph = 1 - 0.175 - 0.12
        aspect = min(0.75, 0.96 * fg.W / (n * ph * fg.H))
        h = int(2 * ph * fg.H)
        w = int(h * aspect)
        for look in LOOKS:
            p = os.path.join(od, f"vol_{look}_{th}.png")
            if not (overwrite or not vc.up_to_date(p, "compare_still")):
                continue
            # tall boxes in narrow columns; the glow seen from below, where it radiates
            view = ("column" if n >= 5 else "upright") + ("_cold" if look == "glow" else "")
            rend = []
            for r, d, s, e in zip(runs, ds, sc, er):
                cam, lo, hi = styles.camera(r, d["zmid"], view, w, h)
                img = styles.render_look(look, r, d, s, th, cam, lo, hi, e, ssaa=1,
                                         nsub=2 if r.N <= 80 else 1, step=0.5 if r.N <= 80 else 0.45)
                rgb = flowlines.still_tubes(vr.over(img, np.array(to_rgb(vc.THEMES[th]["bg"]))), r, r.dumps()[-1],
                                            d, s, look, th, cam, lo, hi, e)
                rend.append(styles.draw_outline(rgb, lo, hi, cam, th, width=2.0, alpha=0.5))
            import compose
            fg.compare_volumes(rend, labels, look, th, p, f"{cs['title']}: {compose.LOOK_TITLE[look].lower()}",
                               sub, er)
    vc.save_json(os.path.join(od, "meta.json"), dict(
        set=name, group=cs["group"], runs=[r.rel for r in runs], tags=[r.tag for r in runs],
        t_tcc=[d["t_tcc"] for d in ds], edot_log10_ranges=[list(e) for e in er]))
    return "stills: done"


def movies(name, cs, themes, overwrite, log=print):
    import vis_common as vc
    import slicemovies as sm
    od = outdir(cs, name)
    os.makedirs(od, exist_ok=True)
    return "movies: " + sm.gallery_movies(cs["runs"], cs["labels"], od, vc.set_card(cs["labels"], cs["sub"]),
                                          themes=themes, overwrite=overwrite, log=None)


def _worker(args):
    name, themes, overwrite, threads, do_stills, do_movies = args
    os.environ["NUMBA_NUM_THREADS"] = str(threads)
    import compare_sets
    cs = compare_sets.comparison_sets()[name]
    t0 = time.time()
    out = []
    try:
        if do_stills:
            out.append(stills(name, cs, themes, overwrite))
        if do_movies:
            out.append(movies(name, cs, themes, overwrite))
        return name, "; ".join(out), time.time() - t0, None
    except Exception:
        return name, "error", time.time() - t0, traceback.format_exc()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--set", action="append")
    ap.add_argument("--group", choices=("da", "kappa", "shear", "resolution"))
    ap.add_argument("--themes", default="dark,light")
    ap.add_argument("--workers", type=int, default=3)
    ap.add_argument("--threads", type=int, default=6)
    ap.add_argument("--overwrite", action="store_true")
    ap.add_argument("--no-stills", action="store_true")
    ap.add_argument("--no-movies", action="store_true")
    ap.add_argument("--list", action="store_true")
    ap.add_argument("--shard", metavar="I/N", help="only part I of N of the selected sets (vis_common.shard)")
    a = ap.parse_args()
    import vis_common as vc
    vc.check_colormaps()
    import compare_sets
    sets = compare_sets.comparison_sets()
    names = [n for n in sets if (not a.set or n in a.set) and (a.group is None or sets[n]["group"] == a.group)]
    # a set costs its runs' slices (the movies) and boxes (the stills)
    names = vc.shard(names, a.shard, name=str,
                     cost=lambda n: sum(r.nx * r.nz + 1e-3 * r.nx * r.ny * r.nz for r in sets[n]["runs"]))
    if a.list:
        for n in names:
            print(f"{sets[n]['group']:10s} {n:28s} " + ", ".join(r.tag for r in sets[n]["runs"]))
        return
    themes = tuple(a.themes.split(","))
    # the big (N = 256) sets last
    names.sort(key=lambda n: max(r.N for r in sets[n]["runs"]))
    jobs = [(n, themes, a.overwrite, a.threads, not a.no_stills, not a.no_movies) for n in names]
    print(f"{len(jobs)} sets", flush=True)
    t0 = time.time()
    if a.workers <= 1:
        res = map(_worker, jobs)
    else:
        import multiprocessing as mp
        res = mp.get_context("spawn").Pool(a.workers, maxtasksperchild=4).imap_unordered(_worker, jobs)
    for k, (n, st, dt, err) in enumerate(res, 1):
        print(f"[{k}/{len(jobs)}] {n}: {st} ({dt / 60:.1f} min)  elapsed {(time.time() - t0) / 60:.1f} min",
              flush=True)
        if err:
            print(err, flush=True)


if __name__ == "__main__":
    main()
