#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Slice movies of every run of trml_analysis_runs.md (see slicemovies.py):
runs/<group>/<tag>/slices_<theme>.mp4, the four fields in the x-z plane at
y = L/2 over the whole run, and slices_zoom_<theme>.mp4, the same over
(z - z_mid)/L in [-1.8, 1]; dark and light theme from one pass over the dumps.
Movies that are up to date (vis_common.up_to_date) are kept unless --overwrite.

  python make_slice_movies.py                       # every run
  python make_slice_movies.py --kind res --workers 2
  python make_slice_movies.py --tag k0_Da1465_N256_M0.665
  python make_slice_movies.py --shard 0/4           # the first of four parts (slurm array task)
"""

import argparse
import os
import sys
import time
import traceback

THIS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, THIS)


def _worker(args):
    rel, kind, themes, overwrite, threads = args
    os.environ["NUMBA_NUM_THREADS"] = str(threads)
    import vis_common as vc
    import slicemovies as sm
    run = vc.RunInfo(rel, kind)
    t0 = time.time()
    try:
        return run.tag, sm.run_movie(run, themes, overwrite, log=None), time.time() - t0, None
    except Exception:
        return run.tag, "error", time.time() - t0, traceback.format_exc()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--kind", choices=("dascan", "res", "mach"))
    ap.add_argument("--tag", action="append")
    ap.add_argument("--maxN", type=int)
    ap.add_argument("--minN", type=int)
    ap.add_argument("--themes", default="dark,light")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--threads", type=int, default=2)
    ap.add_argument("--overwrite", action="store_true")
    ap.add_argument("--shard", metavar="I/N", help="only part I of N of the selected runs (vis_common.shard)")
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    import vis_common as vc
    vc.check_colormaps()
    runs, _ = vc.run_list()
    themes = tuple(a.themes.split(","))
    sel = [r for r in runs if (a.kind is None or r.kind == a.kind) and (not a.tag or r.tag in a.tag)
           and (a.maxN is None or r.N <= a.maxN) and (a.minN is None or r.N >= a.minN)]
    sel = vc.shard(sel, a.shard, cost=lambda r: r.nx * r.nz, name=lambda r: r.tag)
    import slicemovies as sm
    todo = [r for r in sel if a.overwrite or any(
        not vc.up_to_date(p, "movie") for p in sm.run_paths(r, themes).values())]
    todo.sort(key=lambda r: -r.N)                  # the long ones first
    print(f"{len(sel)} runs selected, {len(todo)} to do", flush=True)
    if a.dry_run:
        for r in todo:
            print("  ", r.tag, r.outdir)
        return
    jobs = [(r.rel, r.kind, themes, a.overwrite, a.threads) for r in todo]
    t0 = time.time()
    if a.workers <= 1:
        res = map(_worker, jobs)
    else:
        import multiprocessing as mp
        res = mp.get_context("spawn").Pool(a.workers, maxtasksperchild=10).imap_unordered(_worker, jobs)
    for k, (tag, st, dt, err) in enumerate(res, 1):
        print(f"[{k}/{len(jobs)}] {tag}: {st} ({dt:.0f} s)  elapsed {(time.time() - t0) / 60:.1f} min", flush=True)
        if err:
            print(err, flush=True)


if __name__ == "__main__":
    main()
