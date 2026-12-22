#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""Stills of every run of trml_analysis_runs.md, dark and light theme:

  slice_<theme>.png              the five fields in the x-z plane (y = L/2), t = 10 t_cc,
                                 streamlines of the in-plane flow on v_x / c_s,hot
  slices_timeseries_<theme>.png  the same at t/t_cc = 0.5, 1, 2, 4, 7, 10
  vol_fields_<theme>.png         the five fields in 3D, one strip each (as the slice slide), one camera
  vol_<look>_<theme>.png         one look full frame (T, P, tracer = the passive scalar,
                                 vx = v_x / c_s,hot, edot from the hot side; glow from
                                 the cold side), t = 10 t_cc
  vol_timeseries_<look>_<theme>.png   T and edot at the six times, one camera
Every 3D image carries the velocity's streamlines as tubes (flowlines).
  meta.json                      the run, its times, z_mid and emissivity scale

into runs/<group>/<tag>/ (see vis_common.RunInfo.outdir).  Files that are up
to date (vis_common.up_to_date) are kept unless --overwrite.  Runs are processed by a pool of workers, each with
its own numba threads.

  python make_run_stills.py                    # every run
  python make_run_stills.py --kind res         # one group (dascan, res, mach)
  python make_run_stills.py --tag k0_Da1465_N256_M0.665 --overwrite
  python make_run_stills.py --workers 4 --threads 8 --maxN 80
  python make_run_stills.py --shard 2/4         # the third of four parts (slurm array task)
"""

import argparse
import os
import sys
import time
import traceback

THIS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, THIS)

TS_TIMES = (0.5, 1.0, 2.0, 4.0, 7.0, 10.0)
VOL_LOOKS = ("T", "P", "tracer", "vx", "edot", "glow")
TS_LOOKS = ("T", "edot")


def outputs(run, themes):
    names = []
    for th in themes:
        names += [f"slice_{th}.png", f"slices_timeseries_{th}.png", f"vol_fields_{th}.png"]
        names += [f"vol_{lk}_{th}.png" for lk in VOL_LOOKS]
        names += [f"vol_timeseries_{lk}_{th}.png" for lk in TS_LOOKS]
    return [os.path.join(run.outdir, n) for n in names] + [os.path.join(run.outdir, "meta.json")]


def dump_at(run, files, t_tcc):
    """The dump closest to t / t_cc (dumps every 0.05 t_cc)."""
    import vis_common as vc
    import numpy as np
    times = np.array([vc.dump_time(f) for f in files]) / vc.TCC_CODE
    return int(np.argmin(np.abs(times - t_tcc)))


def run_stills(run, themes=("dark", "light"), overwrite=False, log=print):
    import numpy as np
    import vis_common as vc
    import styles
    import vr
    import figures as fg
    import slices
    import flowlines

    todo = [p for p in outputs(run, themes) if overwrite or not vc.up_to_date(p, "still")]
    if not todo:
        return "skip"
    os.makedirs(run.outdir, exist_ok=True)
    files = run.dumps()
    idx = [dump_at(run, files, t) for t in TS_TIMES]
    ds = [vc.read_window(run, files[i], half=3.6) for i in idx]
    for x, i in zip(ds, idx):                    # the in-plane flow of the slices' streamlines
        x["vplane"] = flowlines.read_plane(run, files[i], x["k0"], x["k1"])
    d = ds[-1]
    fn = files[idx[-1]]
    # one emissivity scale for all stills of the run (the top over the six times)
    tops = [vc.edot_range(x["edot"])[1] for x in ds]
    erange = (max(tops) - vc.EDOT_DECADES, max(tops))
    sc = [styles.scalars(x, erange) for x in ds]
    s = sc[-1]
    nsub = 4 if run.N <= 80 else 2
    step = 0.4 if run.N <= 80 else 0.45

    def want(name):
        p = os.path.join(run.outdir, name)
        return p if (overwrite or not vc.up_to_date(p, "still")) else None

    for th in themes:
        p = want(f"slice_{th}.png")
        if p:
            slices.slice_figure(run, d, th, p, erange=erange)
        p = want(f"slices_timeseries_{th}.png")
        if p:
            fg.timeseries_slices(run, ds, th, p, erange)
        # full-frame looks (one camera per look: hot side, or the cold side for glow)
        for look in VOL_LOOKS:
            p = want(f"vol_{look}_{th}.png")
            if not p:
                continue
            view = "hero_cold" if look == "glow" else "hero"
            cam, lo, hi = styles.camera(run, d["zmid"], view, fg.W, fg.H)
            img = styles.render_look(look, run, d, s, th, cam, lo, hi, erange, ssaa=1, nsub=nsub, step=step)
            rgb = flowlines.still_tubes(vr.over(img, vc.vr_background(th, fg.H, fg.W)), run, fn, d, s, look, th,
                                        cam, lo, hi, erange)
            rgb = styles.draw_outline(rgb, lo, hi, cam, th, width=1.6, alpha=0.5)
            import compose
            rgb = compose.end_labels(rgb, cam, lo, hi, th, size=22)
            fg.look_still(run, d, rgb, look, th, p, erange)
        # the five fields, one camera
        p = want(f"vol_fields_{th}.png")
        if p:
            # one strip per field as on the slice slide: the long box (z_mid
            # +- 3.5 L) nearly side-on, the same camera for all five
            w, h = fg.volume_strip_px()
            cam, lo, hi = styles.camera(run, d["zmid"], "strip", w, h)
            rend = {}
            for look in vc.FIELD_ORDER:
                img = styles.render_look(look, run, d, s, th, cam, lo, hi, erange, ssaa=1, nsub=nsub, step=step)
                rgb = flowlines.still_tubes(vr.over(img, vc.vr_background(th, h, w)), run, fn, d, s, look, th,
                                            cam, lo, hi, erange, r_px=3.0, levels=flowlines.Z_LEVELS_WIDE)
                rend[look] = styles.draw_outline(rgb, lo, hi, cam, th, width=1.6, alpha=0.5)
            fg.volume_panel(run, d, rend, th, p, erange)
        # time series in 3D: one camera (the box at the last z_mid) for all six
        for look in TS_LOOKS:
            p = want(f"vol_timeseries_{look}_{th}.png")
            if not p:
                continue
            w, h = 1200, 675
            cam, lo, hi = styles.camera(run, d["zmid"], "hero", w, h)
            rend = []
            for x, sx, i in zip(ds, sc, idx):
                img = styles.render_look(look, run, x, sx, th, cam, lo, hi, erange, ssaa=1, nsub=nsub, step=step)
                rgb = flowlines.still_tubes(vr.over(img, vc.vr_background(th, h, w)), run, files[i], x, sx, look,
                                            th, cam, lo, hi, erange)
                rend.append(styles.draw_outline(rgb, lo, hi, cam, th, width=1.4, alpha=0.5))
            fg.timeseries_volume(run, rend, ds, look, th, p, erange)
    vc.save_json(os.path.join(run.outdir, "meta.json"), dict(
        run=run.rel, tag=run.tag, kind=run.kind, kappa_over_kappa_Sp=run.kappa, Da=run.Da, N=run.N,
        mach=run.M, t_tcc=[x["t_tcc"] for x in ds], dumps=[os.path.basename(files[i]) for i in idx],
        zmid_L=[x["zmid"] for x in ds], edot_log10_range=list(erange),
        note="edot = E_dot_cool / cell volume [erg s^-1 cm^-3]; p/k_B from PRS with the run's [Units]"))
    return "done"


def _worker(args):
    rel, kind, themes, overwrite, threads = args
    os.environ["NUMBA_NUM_THREADS"] = str(threads)
    import vis_common as vc
    run = vc.RunInfo(rel, kind)
    t0 = time.time()
    try:
        st = run_stills(run, themes, overwrite)
        return run.tag, st, time.time() - t0, None
    except Exception:
        return run.tag, "error", time.time() - t0, traceback.format_exc()


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--kind", choices=("dascan", "res", "mach"))
    ap.add_argument("--tag", action="append")
    ap.add_argument("--maxN", type=int, default=None)
    ap.add_argument("--minN", type=int, default=None)
    ap.add_argument("--themes", default="dark,light")
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--threads", type=int, default=8)
    ap.add_argument("--overwrite", action="store_true")
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--shard", metavar="I/N", help="only part I of N of the selected runs (vis_common.shard)")
    a = ap.parse_args()
    import vis_common as vc
    vc.check_colormaps()
    runs, _ = vc.run_list()
    sel = [r for r in runs if (a.kind is None or r.kind == a.kind) and (not a.tag or r.tag in a.tag)
           and (a.maxN is None or r.N <= a.maxN) and (a.minN is None or r.N >= a.minN)]
    sel = vc.shard(sel, a.shard, cost=lambda r: r.nx * r.ny * r.nz, name=lambda r: r.tag)
    themes = tuple(a.themes.split(","))
    todo = [r for r in sel if a.overwrite or any(not vc.up_to_date(p, "still") for p in outputs(r, themes))]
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
        pool = mp.get_context("spawn").Pool(a.workers, maxtasksperchild=8)
        res = pool.imap_unordered(_worker, jobs)
    for k, (tag, st, dt, err) in enumerate(res, 1):
        print(f"[{k}/{len(jobs)}] {tag}: {st} ({dt:.0f} s)  elapsed {(time.time() - t0) / 60:.1f} min", flush=True)
        if err:
            print(err, flush=True)


if __name__ == "__main__":
    main()
