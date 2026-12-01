"""Reduce the LArSoft SBND LightSource run into a g4ref-format product and compare it with sbnd-g4ref-original.

    python reduce_compare.py RUN_DIR PRODUCT_DIR --nph N --k K     (sbnd-g4ref-original built: lumen-tpc refs/README.md)

RUN_DIR holds task_*/photons.npz (parse_dump.py) and task_*/g4.log. Each task ran K events per source, NPH photons
each, the sources cycling in sources.cfg order (event i is source i % S). The product's sensor index is the OpChannel
(= the GDML physvol copy number, which artg4tk's PhotonSD records and PhotonHitConverter uses as the channel); its
sensors.csv rows are the reference's rows of the same copy number (same GDML file, sha256 checked by the caller).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path

import numpy as np
from scipy import stats

import lumen_tpc
from lumen.compare import references
from lumen.compare.charge import geant4_ratio, read_reference

REF = references.product("sbnd-g4ref-original", None, [lumen_tpc.REFERENCES])  # g4ref's run of the same sources
VIS_EV = 6.19  # PhotonHitConverter's split: above, direct (VUV); at or below, "Reflected" (wavelength-shifted)


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def copy_of(path):
    return int(re.search(r":(\d+)@\d+$", path).group(1))


def reduce(run, out, nph, k):
    ref_rows = (REF / "sensors.csv").read_text().splitlines()
    by_copy = {copy_of(r.split(",")[1]): r.split(",", 1)[1] for r in ref_rows[1:]}
    cfg = np.loadtxt(REF / "sources.cfg", comments="#", ndmin=2)
    ns = len(cfg)
    src, sen, t, e, wls, tasks, seeds = [], [], [], [], [], [], []
    for d in sorted(run.glob("task_*"), key=lambda p: int(p.name.split("_")[1])):
        f = d / "photons.npz"
        if not f.exists():
            continue
        z = np.load(f)
        nev = len(z["event_ids"])
        if nev != ns * k:  # an event with no photon at all would be missing from the dump: not expected here
            print(f"skip {d.name}: {nev} events, want {ns * k}")
            continue
        g4 = (d / "g4.log").read_text(errors="replace")
        if "g4 rc" in g4 and "g4 rc 0" not in g4:
            continue
        src.append(z["event"] % ns)
        sen.append(z["channel"])
        t.append(z["t"])
        e.append(z["E"])
        wls.append((z["E"] <= VIS_EV).astype(np.int8))
        tasks.append(d.name)
        seeds.append(int(re.search(r"SEED=(\d+)", (d / "task.log").read_text()).group(1)) if (d / "task.log").exists()
                     else None)  # fmt: skip
    out.mkdir(parents=True, exist_ok=True)
    hits = dict(src=np.concatenate(src).astype(np.int32), sensor=np.concatenate(sen).astype(np.int32),
                t=np.concatenate(t).astype(np.float32), E=np.concatenate(e).astype(np.float32),
                wls=np.concatenate(wls))  # fmt: skip
    np.savez_compressed(out / "hits.npz", **hits)
    (out / "sensors.csv").write_text("\n".join([ref_rows[0]] + [f"{c},{by_copy[c]}" for c in sorted(by_copy)]) + "\n")
    launched = [float(nph) * k * len(tasks)] * ns
    (out / "launched.json").write_text(json.dumps(launched))
    (out / "sources.cfg").write_text((REF / "sources.cfg").read_text())
    return hits, launched, tasks


def compare(out):
    a, b = read_reference(out), read_reference(REF)  # a: LArSoft, b: g4ref
    # g4ref's sensor index -> copy number (= LArSoft OpChannel, a's sensor index)
    ref_rows = (REF / "sensors.csv").read_text().splitlines()[1:]
    copy = np.array([copy_of(r.split(",")[1]) for r in ref_rows])
    dmax = np.abs(a["centres"][copy] - b["centres"]).max()
    rows = []
    for s in range(len(a["launched"])):
        ma, mb = a["hits"]["src"] == s, b["hits"]["src"] == s
        na = np.bincount(a["hits"]["sensor"][ma], minlength=len(a["centres"])).astype(float)
        nb = np.bincount(copy[b["hits"]["sensor"][mb]], minlength=len(a["centres"])).astype(float)
        r = geant4_ratio(na, nb, a["launched"][s], b["launched"][s])
        res = dict(src=s, x_mm=a["x_mm"][s].tolist(), n_lar=int(na.sum()), n_g4ref=int(nb.sum()), ratio=r["ratio"],
                   err=r["err"], z=r["z"], chi2=r["chi2"], ndf=r["ndf"])  # fmt: skip
        for tag, sel_a, sel_b in (("vuv", a["hits"]["wls"][ma] == 0, b["hits"]["wls"][mb] == 0),
                                  ("vis", a["hits"]["wls"][ma] == 1, b["hits"]["wls"][mb] == 1)):  # fmt: skip
            ka, kb = float(sel_a.sum()), float(sel_b.sum())
            q = (ka / a["launched"][s]) / (kb / b["launched"][s]) if kb else float("nan")
            res[f"ratio_{tag}"] = q
            res[f"err_{tag}"] = q * np.sqrt(1 / max(ka, 1) + 1 / max(kb, 1))
        ta, tb = a["hits"]["t"][ma].astype(np.float64), b["hits"]["t"][mb].astype(np.float64)
        res.update(t_mean_lar=ta.mean(), t_mean_g4ref=tb.mean(),
                   dt_mean=ta.mean() - tb.mean(), dt_err=np.sqrt(ta.var() / len(ta) + tb.var() / len(tb)),
                   ks=stats.ks_2samp(ta, tb).statistic, ks_p=stats.ks_2samp(ta, tb).pvalue,
                   t_med_lar=float(np.median(ta)), t_med_g4ref=float(np.median(tb)))  # fmt: skip
        ta_v, tb_v = ta[a["hits"]["wls"][ma] == 0], tb[b["hits"]["wls"][mb] == 0]
        res.update(ks_vuv=stats.ks_2samp(ta_v, tb_v).statistic, ks_vuv_p=stats.ks_2samp(ta_v, tb_v).pvalue,
                   dt_mean_vuv=ta_v.mean() - tb_v.mean())  # fmt: skip
        rows.append(res)
    return rows, dmax


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("run", type=Path)
    ap.add_argument("product", type=Path)
    ap.add_argument("--nph", type=int, required=True)
    ap.add_argument("--k", type=int, required=True)
    ap.add_argument("--producer", type=Path, help="producer JSON to complete with tasks and launched")
    a = ap.parse_args()
    hits, launched, tasks = reduce(a.run, a.product, a.nph, a.k)
    print(f"tasks {len(tasks)}, hits {len(hits['t'])}, launched per source {launched[0]:.4g}")
    if a.producer:
        p = json.loads(a.producer.read_text())
        p.update(tasks=len(tasks), launched_per_source=launched[0], hits=int(len(hits["t"])),
                 files={f: "sha256:" + sha(a.product / f) for f in ("hits.npz", "sensors.csv", "launched.json",
                                                                    "sources.cfg")})  # fmt: skip
        (a.product / "producer.json").write_text(json.dumps(p, indent=1))
    rows, dmax = compare(a.product)
    print(f"sensor centres: max |LArSoft row - g4ref row| by copy number = {dmax:.3g} mm")
    print(
        "src  n_lar    n_g4ref  ratio(+-err)        z      ratio_vuv        ratio_vis        chi2/ndf     "
        "<t>lar <t>g4r  dt(+-)          KS(p)          KS_vuv(p)"
    )
    for r in rows:
        print(
            f"{r['src']:3d} {r['n_lar']:8d} {r['n_g4ref']:8d}  {r['ratio']:.4f}+-{r['err']:.4f} {r['z']:6.2f}  "
            f"{r['ratio_vuv']:.4f}+-{r['err_vuv']:.4f}  {r['ratio_vis']:.4f}+-{r['err_vis']:.4f}  "
            f"{r['chi2']:7.1f}/{r['ndf']:3d}  {r['t_mean_lar']:6.2f} {r['t_mean_g4ref']:6.2f} "
            f"{r['dt_mean']:+.3f}+-{r['dt_err']:.3f}  {r['ks']:.4f}({r['ks_p']:.2g})  "
            f"{r['ks_vuv']:.4f}({r['ks_vuv_p']:.2g})"
        )
    (a.product.parent / f"compare_{a.product.name}.json").write_text(json.dumps(rows, indent=1, default=float))


if __name__ == "__main__":
    main()
