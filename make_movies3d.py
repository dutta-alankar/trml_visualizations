#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""3D movies (MP4, 1920 x 1080, 30 fps) of showcase runs and pairs of runs,
dark and light theme (see movies3d.py for what each kind shows):

  pairs   two boxes side by side, hot gas on top:
            <name>_solo_<field>_<theme>.mp4    one field, the camera orbiting and zooming
            <name>_cycle_<field>_<theme>.mp4   <field> primary; pauses at t = 2, 5, 10 t_cc
                                               to cycle through the other fields
  singles one box lying across the frame:
            <name>_solo_<field>_<theme>.mp4, <name>_cycle_<field>_<theme>.mp4
            <name>_fields_<theme>.mp4          the five fields at once (three over two), one camera

into movies3d/pairs/<name>/ and movies3d/single/<name>/.  Each opens on the
title card (the title and the runs' parameters).  Existing movies are kept
when up to date (vis_common.up_to_date; --overwrite to redo).  A run (or pair)
not in the registry can be given by tags:

  python make_movies3d.py --list
  python make_movies3d.py --only da_k0_N40 --threads 32
  python make_movies3d.py --order-index 3 --themes dark   # ORDER[3], dark theme (slurm array task)
  python make_movies3d.py --only da_k0_N40 --zoom          # the zoom variants: (z - z_mid)/L in [-1.8, 1]
  python make_movies3d.py --list-tasks                     # the slurm array: task -> item, theme, variant
  python make_movies3d.py --task 30                        # one array task
  python make_movies3d.py --pair k0_Da14.65_N40_M0.665 k0_Da1465_N40_M0.665 --name mypair
  python make_movies3d.py --single k2.164_Da1465_N80_M0.665
"""

import argparse
import os
import sys
import time

THIS = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, THIS)


def _sel(kind=None, **kw):
    return dict(kind=kind, **kw)


SUB_FID = r"$\mathcal{M} = 0.665$"
# name -> (runs, panel labels, subtitle); runs as vis_common.select() keywords
PAIRS = {
    "da_k0_N40": ([_sel("dascan", kappa=0, Da=14.649, N=40), _sel("dascan", kappa=0, Da=1464.9, N=40)],
                  [r"$\mathrm{Da} = 14.65$", r"$\mathrm{Da} = 1465$"],
                  r"$\kappa = 0,\ \ N = 40,\ \ \mathcal{M} = 0.665$"),
    "shear_k0_Da1465_N40": ([_sel("mach", kappa=0, Da=1464.9, N=40, M=0.0665),
                             _sel("mach", kappa=0, Da=1464.9, N=40, M=0.9245)],
                            [r"$\mathcal{M} = 0.0665$", r"$\mathcal{M} = 0.925$"],
                            r"$\kappa = 0,\ \ \mathrm{Da} = 1465,\ \ N = 40$"),
    "kappa_Da1.465e4_N40": ([_sel("dascan", kappa=0, Da=14649.0, N=40), _sel("dascan", kappa=32.465, Da=14649.0, N=40)],
                            [r"$\kappa = 0$", r"$\kappa = 32.5\,\kappa_\mathrm{Sp}$"],
                            r"$\mathrm{Da} = 1.465\times10^{4},\ \ N = 40,\ \ \mathcal{M} = 0.665$"),
    "da_k0_N40_wide": ([_sel("dascan", kappa=0, Da=1.4649, N=40), _sel("dascan", kappa=0, Da=146490.0, N=40)],
                       [r"$\mathrm{Da} = 1.465$", r"$\mathrm{Da} = 1.465\times10^{5}$"],
                       r"$\kappa = 0,\ \ N = 40,\ \ \mathcal{M} = 0.665$"),
    "kappa_Da1465_N80": ([_sel("res", kappa=0, Da=1464.9, N=80), _sel("res", kappa=10.8217, Da=1464.9, N=80)],
                         [r"$\kappa = 0$", r"$\kappa = 10.8\,\kappa_\mathrm{Sp}$"],
                         r"$\mathrm{Da} = 1465,\ \ N = 80,\ \ \mathcal{M} = 0.665$"),
    "res_k0_Da1465": ([_sel("dascan", kappa=0, Da=1464.9, N=40), _sel("res", kappa=0, Da=1464.9, N=256)],
                      [r"$N = 40$", r"$N = 256$"],
                      r"$\kappa = 0,\ \ \mathrm{Da} = 1465,\ \ \mathcal{M} = 0.665$"),
    "da_k0_N256": ([_sel("res", kappa=0, Da=14.649, N=256), _sel("res", kappa=0, Da=1464.9, N=256)],
                   [r"$\mathrm{Da} = 14.65$", r"$\mathrm{Da} = 1465$"],
                   r"$\kappa = 0,\ \ N = 256,\ \ \mathcal{M} = 0.665$"),
    "res_k0_Da14.65": ([_sel("dascan", kappa=0, Da=14.649, N=40), _sel("res", kappa=0, Da=14.649, N=256)],
                       [r"$N = 40$", r"$N = 256$"],
                       r"$\kappa = 0,\ \ \mathrm{Da} = 14.65,\ \ \mathcal{M} = 0.665$"),
}
SINGLES = {
    "k0_Da1465_N40": _sel("dascan", kappa=0, Da=1464.9, N=40),
    "k10.8_Da1465_N80": _sel("res", kappa=10.8217, Da=1464.9, N=80),
    "k0_Da1465_N256": _sel("res", kappa=0, Da=1464.9, N=256),
    "k0_Da14.65_N256": _sel("res", kappa=0, Da=14.649, N=256),
}
# the order of a full pass: one quick pair, then the N = 256 showpieces
ORDER = ["da_k0_N40", "k0_Da1465_N256", "da_k0_N256", "res_k0_Da1465", "shear_k0_Da1465_N40",
         "kappa_Da1.465e4_N40", "kappa_Da1465_N80", "da_k0_N40_wide", "k0_Da1465_N40", "k10.8_Da1465_N80",
         "k0_Da14.65_N256", "res_k0_Da14.65"]


def tasks():
    """The slurm array's tasks (name, theme, zoom): every item's full movies in
    ORDER, one theme a task, then the zoom variants of the single runs.  The
    pairs have none: their standing boxes already show (z - z_mid)/L in
    [-1.4, 1.1], and the zoom window [-1.8, 1] would show them smaller, not
    closer (`--only <pair> --zoom` still makes it)."""
    themes = ("dark", "light")
    out = [(n, th, False) for n in ORDER for th in themes]
    return out + [(n, th, True) for n in ORDER if n in SINGLES for th in themes]


def one(runs, s):
    import vis_common as vc
    kw = {k: v for k, v in s.items() if v is not None}
    found = vc.select(runs, **kw)
    if len(found) != 1:
        raise ValueError(f"{s}: {len(found)} runs match")
    return found[0]


ZOOM = False


def make(name, runs_sel, labels, card, outdir, themes, kinds, overwrite, n_dumps, log):
    import movies3d
    m = movies3d.Movie3D(runs_sel, labels, outdir, name, card=card, themes=themes, kinds=kinds,
                         overwrite=overwrite, n_dumps=n_dumps, log=log, zoom=ZOOM)
    log(f"{name}: {len(m.streams)} movies to make, {m.n} dumps, pauses at dumps {sorted(m.pauses)}")
    t0 = time.time()
    m.run()
    log(f"{name}: done in {(time.time() - t0) / 60:.1f} min")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--only", action="append", help="registry names (default: all, in ORDER)")
    ap.add_argument("--order-index", type=int, metavar="K", help="the registry item ORDER[K] alone")
    ap.add_argument("--task", type=int, metavar="K", help="slurm array task K of tasks(): one item, theme, variant")
    ap.add_argument("--list-tasks", action="store_true")
    ap.add_argument("--pair", nargs=2, metavar="TAG")
    ap.add_argument("--single", metavar="TAG")
    ap.add_argument("--name")
    ap.add_argument("--labels", nargs=2)
    ap.add_argument("--themes", default="dark,light")
    ap.add_argument("--kinds", default=None, help="comma list of solo,cycle,fields")
    ap.add_argument("--threads", type=int, default=None)
    ap.add_argument("--n-dumps", type=int, default=None)
    ap.add_argument("--overwrite", action="store_true")
    ap.add_argument("--zoom", action="store_true", help="the zoom variants (box cut to styles.ZOOM_Z)")
    ap.add_argument("--list", action="store_true")
    a = ap.parse_args()
    if a.list_tasks:
        for k, (n, th, z) in enumerate(tasks()):
            print(f"{k:3d}  {n:24s} {th:6s} {'zoom' if z else 'full'}")
        return
    if a.task is not None:
        n, th, z = tasks()[a.task]
        a.only, a.order_index, a.themes, a.zoom = [n], None, th, z
    global ZOOM
    ZOOM = a.zoom
    if a.threads:
        os.environ["NUMBA_NUM_THREADS"] = str(a.threads)
    import vis_common as vc
    vc.check_colormaps()
    runs, _ = vc.run_list()
    themes = tuple(a.themes.split(","))
    logdir = os.path.join(vc.OUT, "logs")
    os.makedirs(logdir, exist_ok=True)

    def logger(name):
        tail = ("_zoom" if a.zoom else "") + (f"_{themes[0]}" if len(themes) == 1 else "")
        path = os.path.join(logdir, f"movies3d_{name}{tail}.log")

        def log(msg):
            line = f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {msg}"
            print(line, flush=True)
            with open(path, "a") as f:
                f.write(line + "\n")
        return log

    if a.list:
        for n in ORDER:
            if n in PAIRS:
                print(f"pair   {n:24s}", [one(runs, s).tag for s in PAIRS[n][0]])
            else:
                print(f"single {n:24s}", one(runs, SINGLES[n]).tag)
        return
    by_tag = {r.tag: r for r in runs}
    if a.pair:
        rr = [by_tag[t] for t in a.pair]
        name = a.name or f"{rr[0].tag}__vs__{rr[1].tag}"
        labels = a.labels or [r.label(short=True) for r in rr]
        kinds = tuple((a.kinds or "solo,cycle").split(","))
        card = vc.dotted(rr[0].label()) + "  vs  " + vc.dotted(rr[1].label())
        make(name, rr, labels, card, os.path.join(vc.OUT, "movies3d", "pairs", name), themes, kinds,
             a.overwrite, a.n_dumps, logger(name))
        return
    if a.single:
        r = by_tag[a.single]
        name = a.name or r.tag
        kinds = tuple((a.kinds or "solo,cycle,fields").split(","))
        make(name, [r], [r.label()], vc.run_card(r), os.path.join(vc.OUT, "movies3d", "single", name), themes,
             kinds, a.overwrite, a.n_dumps, logger(name))
        return
    names = [ORDER[a.order_index]] if a.order_index is not None else (a.only or ORDER)
    for n in names:
        if n in PAIRS:
            sels, labels, sub = PAIRS[n]
            rr = [one(runs, s) for s in sels]
            kinds = tuple((a.kinds or "solo,cycle").split(","))
            make(n, rr, labels, vc.set_card(labels, sub), os.path.join(vc.OUT, "movies3d", "pairs", n), themes,
                 kinds, a.overwrite, a.n_dumps, logger(n))
        elif n in SINGLES:
            r = one(runs, SINGLES[n])
            kinds = tuple((a.kinds or "solo,cycle,fields").split(","))
            make(n, [r], [r.label()], vc.run_card(r), os.path.join(vc.OUT, "movies3d", "single", n), themes,
                 kinds, a.overwrite, a.n_dumps, logger(n))
        else:
            raise SystemExit(f"unknown name {n}")


if __name__ == "__main__":
    main()
