#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""The comparison sets: runs that differ in one parameter, side by side.

  da/da_k<k>            Da from 0.15 to 7.3e5 (8 values) at each kappa, N = 40
  kappa/kappa_Da<Da>    kappa/kappa_Sp from 0 to 32 (6 values) at Da = 14.6 ... 1.5e5, N = 40
  kappa/kappa_Da<Da>_M0.248   the kappa scan of the shear-Mach 0.248 runs
  shear/shear_Da<Da>    shear Mach 0.067 to 0.92 at Da = 1465 ... 7.3e5, kappa = 0, N = 40
  resolution/res_k<k>_Da<Da>  the resolution ladders, N = 40 ... 256

Each set: name -> dict(group, runs, labels, title, sub) with labels the
varying parameter (mathtext) and sub the fixed ones.
"""

import vis_common as vc

DA8 = (0.14649, 1.4649, 14.649, 146.49, 1464.9, 14649.0, 146490.0, 732450.0)
K6 = (0.0, 0.0541, 0.3, 2.1643, 10.8217, 32.465)
DA_K = (14.649, 1464.9, 14649.0, 146490.0)
DA_M = (1464.9, 4394.7, 14649.0, 146490.0, 732450.0)


def _da(x):
    return rf"$\mathrm{{Da}} = {vc.fmt_num(x)}$"


def _k(x):
    return r"$\kappa = 0$" if x == 0 else rf"$\kappa = {vc.fmt_num(x, 3)}\,\kappa_\mathrm{{Sp}}$"


def _m(x):
    return rf"$\mathcal{{M}} = {x:.3g}$"


def _one(runs, **kw):
    r = vc.select(runs, **kw)
    return r[0] if len(r) == 1 else None


def comparison_sets():
    runs, ladders = vc.run_list()
    out = {}
    kappas = sorted({round(r.kappa, 6): r.kappa for r in runs if r.kind == "dascan"}.values())
    for k in kappas:
        rr = [_one(runs, kind="dascan", kappa=k, Da=da, N=40) for da in DA8]
        rr = [r for r in rr if r is not None]
        ktag = rr[0].ktag
        out[f"da_k{ktag}"] = dict(group="da", runs=rr, labels=[_da(r.Da) for r in rr],
                                  title="Across Damköhler number",
                                  sub=_k(k)[:-1] + r",\ \ N = 40,\ \ \mathcal{M} = 0.665$")
    for da in DA_K:
        rr = [_one(runs, kind="dascan", kappa=k, Da=da, N=40, rtol=2e-2) for k in K6]
        rr = [r for r in rr if r is not None]
        out[f"kappa_Da{vc.fmt_num(da).replace(chr(92) + 'times10^{', 'e').replace('}', '')}"] = dict(
            group="kappa", runs=rr, labels=[_k(r.kappa) for r in rr], title="Across thermal conduction",
            sub=_da(da)[:-1] + r",\ \ N = 40,\ \ \mathcal{M} = 0.665$")
    mk = sorted([r for r in runs if r.kind == "mach" and abs(r.M - 0.248) < 1e-3 and abs(r.Da - 14649.0) < 1],
                key=lambda r: r.kappa)
    if len(mk) > 1:
        out["kappa_Da1.465e4_M0.248"] = dict(group="kappa", runs=mk, labels=[_k(r.kappa) for r in mk],
                                             title="Across thermal conduction",
                                             sub=_da(14649.0)[:-1] + r",\ \ N = 40,\ \ \mathcal{M} = 0.248$")
    for da in DA_M:
        rr = [r for r in runs if r.kind == "mach" and r.kappa == 0 and abs(r.Da - da) <= 2e-3 * da]
        fid = _one(runs, kind="dascan", kappa=0, Da=da, N=40)
        if fid is not None:
            rr.append(fid)
        rr = sorted(rr, key=lambda r: r.M)
        if len(rr) > 1:
            name = "shear_Da" + vc.fmt_num(da).replace("\\times10^{", "e").replace("}", "")
            out[name] = dict(group="shear", runs=rr, labels=[_m(r.M) for r in rr], title="Across shear Mach number",
                             sub=r"$\kappa = 0,\ \ " + _da(da)[1:-1] + r",\ \ N = 40$")
    for (k, da), rr in sorted(ladders.items()):
        if len(rr) < 2:
            continue
        name = f"res_k{rr[0].ktag}_Da{vc.fmt_num(da).replace(chr(92) + 'times10^{', 'e').replace('}', '')}"
        out[name] = dict(group="resolution", runs=rr, labels=[rf"$N = {r.N}$" for r in rr],
                         title="Across resolution",
                         sub=_k(k)[:-1] + r",\ \ " + _da(da)[1:-1] + r",\ \ \mathcal{M} = 0.665$")
    return out


if __name__ == "__main__":
    for n, s in comparison_sets().items():
        print(f"{s['group']:10s} {n:28s} {len(s['runs'])}: " + ", ".join(r.tag for r in s["runs"]))
