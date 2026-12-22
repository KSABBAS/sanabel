"""posthoc_v2: CPU analyses of batch 3 (audit v2, package sanabel-v2, D-036).

Per-image predictions only (results/<exp>/preds_*.csv), so every number traces to a CSV row.

  provenance   for every new source: how many images are copies of earlier sources (and of which),
               how many are copies inside the source, how many are left (from the v2 ledger)
  by_source    every model x every test set (test, ext_test=S10, each ext2 source, test_new):
               n, classes present, macro-F1 + 95% bootstrap CI, accuracy + CI, majority baseline,
               and macro-F1 when the model may only choose among the classes the source has
  v1_vs_v2     McNemar on the same images: model trained on v1 vs the same recipe on v2
  severity     S12 (YELLOW-RUST-19): yellow-rust recall per severity level (R ... S) and
               healthy specificity (level 0)
  near_dup     E29 (DINOv2-L features): cosine of every ext2 image to its nearest train image,
               and every macro-F1 again without images above 0.95
  repro        X-models: re-evaluated test / ext_test vs. the numbers of the original run
"""
from __future__ import annotations

import csv
import json
from pathlib import Path

from .. import env
from ..queue_guard import superseded
from .data_audit import _read_csv
from .posthoc import _classes, accuracy, bootstrap, macro_f1, mcnemar

SPLITS = ("test", "ext_test", "ext2", "test_new")

DEFAULT_SPEC = {
    "exps": ["X06", "X05", "X01", "X23", "X08", "X10", "X20", "X07", "X09", "X19", "X21", "X22", "X24",
             "E26", "E28", "E25", "E27", "E29"],
    "pairs": [["E26", "X06"], ["E27", "X01"], ["E25", "X22"], ["E28", "X22"], ["E28", "E25"], ["E26", "E28"],
              ["X06", "X22"], ["X06", "X01"]],
    "severity_source": "S12",
    "near_dup_exp": "E29", "near_dup_th": 0.95,
    "package": "sanabel-v2", "work_name": "work_v2",
    "old_sources": ["S0", "S1", "S2", "S3", "S4", "S5", "S6", "S8", "S10"],
    "new_sources": ["S11", "S12", "S13", "S14", "S15", "S16", "S17", "S18", "S19"],
    "out_name": "posthoc_v2",
}


def _preds(res: Path, exp: str) -> dict:
    out = {}
    for s in ("val",) + SPLITS:
        f = res / exp / f"preds_{s}.csv"
        if f.exists():
            with open(f, newline="", encoding="utf-8") as fh:
                out[s] = list(csv.DictReader(fh))
    return out


def _groups(P: dict) -> dict:
    """Test sets: whole splits, plus one group per source inside ext2."""
    g = {}
    for s in SPLITS:
        if P.get(s):
            g[s] = P[s]
    for r in P.get("ext2", []):
        g.setdefault(f"ext2:{r['source']}", []).append(r)
    return g


def _score(rows) -> dict:
    cls_all = _classes(rows)
    present = sorted({r["label"] for r in rows})
    y = [r["label"] for r in rows]
    p = [r["pred"] for r in rows]
    (flo, fhi), (alo, ahi) = bootstrap(y, p, present)
    # the same images when the model may only choose among the classes this test set has
    pr = [max(present, key=lambda c: float(r.get(f"p_{c}", 0))) for r in rows]
    maj = max(present, key=y.count)
    return {"n": len(y), "classes_present": "|".join(present), "k_present": len(present),
            "macro_f1": round(macro_f1(y, p, present), 4), "f1_ci": f"{flo:.3f}-{fhi:.3f}",
            "accuracy": round(accuracy(y, p), 4), "acc_ci": f"{alo:.3f}-{ahi:.3f}",
            "macro_f1_restricted": round(macro_f1(y, pr, present), 4),
            "pred_outside_present_pct": round(100 * sum(1 for x in p if x not in present) / max(1, len(p)), 2),
            "majority_class": maj, "majority_acc": round(y.count(maj) / max(1, len(y)), 4),
            "majority_macro_f1": round(macro_f1(y, [maj] * len(y), present), 4),
            "n_classes_model": len(cls_all)}


def provenance(run, work: Path, old_sources: list, new_sources: list) -> list:
    led = _read_csv(work / "ledger.csv.gz")
    by_cluster: dict = {}
    for r in led:
        if r.get("cluster"):
            by_cluster.setdefault(r["cluster"], set()).add(r["source"])
    rows = []
    for s in new_sources:
        mine = [r for r in led if r["source"] == s]
        ok = [r for r in mine if r.get("status") == "ok" and r.get("cluster")]
        with_old = [r for r in ok if by_cluster[r["cluster"]] & set(old_sources)]
        olds: dict = {}
        for r in with_old:
            for o in sorted(by_cluster[r["cluster"]] & set(old_sources)):
                olds[o] = olds.get(o, 0) + 1
        clusters_own = {r["cluster"] for r in ok if r not in with_old}
        rows.append({"source": s, "files": len(mine), "readable": len(ok),
                     "rejected": len(mine) - len(ok),
                     "copies_of_earlier_sources": len(with_old),
                     "copies_of_earlier_pct": round(100 * len(with_old) / max(1, len(ok)), 1),
                     "earlier_sources_hit": "|".join(f"{k}:{v}" for k, v in sorted(olds.items(), key=lambda x: -x[1])),
                     "unique_new_clusters": len(clusters_own),
                     "copies_inside_source": len(ok) - len(with_old) - len(clusters_own)})
    run.write_table("provenance_v2", rows)
    return rows


def by_source(run, res: Path, exps: list) -> list:
    out = []
    for e in exps:
        P = _preds(res, e)
        for g, rows in _groups(P).items():
            if rows:
                out.append({"exp": e, "set": g, **_score(rows)})
    run.write_table("ext2_by_source", out)
    return out


def v1_vs_v2(run, res: Path, pairs_: list) -> list:
    out = []
    for a, b in pairs_:
        Ga, Gb = _groups(_preds(res, a)), _groups(_preds(res, b))
        for g in Ga:
            if g not in Gb:
                continue
            A = {r["uid"]: r for r in Ga[g]}
            B = {r["uid"]: r for r in Gb[g]}
            common = [u for u in A if u in B]
            if not common:
                continue
            y = [A[u]["label"] for u in common]
            present = sorted(set(y))
            bb, cc, p = mcnemar(y, [A[u]["pred"] for u in common], [B[u]["pred"] for u in common])
            out.append({"a": a, "b": b, "set": g, "n": len(common),
                        "f1_a": round(macro_f1(y, [A[u]["pred"] for u in common], present), 4),
                        "f1_b": round(macro_f1(y, [B[u]["pred"] for u in common], present), 4),
                        "a_right_b_wrong": bb, "a_wrong_b_right": cc, "p_value": round(p, 6),
                        "significant_0.05": p < 0.05})
    run.write_table("v1_vs_v2_mcnemar", out)
    return out


def severity(run, res: Path, exps: list, work: Path, source: str) -> list:
    dec = {r["uid"]: r.get("severity", "") for r in _read_csv(work / "v2_decisions.csv") if r["source"] == source}
    out = []
    for e in exps:
        rows = [r for r in _preds(res, e).get("ext2", []) if r["source"] == source]
        lv: dict = {}
        for r in rows:
            lv.setdefault(dec.get(r["uid"], "?"), []).append(r)
        for level in ("0", "R", "MR", "MRMS", "MS", "S", "?"):
            rs = lv.get(level) or []
            if not rs:
                continue
            want = "healthy" if level == "0" else "yellow_rust"
            hit = sum(1 for r in rs if r["pred"] == want)
            any_rust = sum(1 for r in rs if r["pred"] in ("yellow_rust", "leaf_rust", "stem_rust"))
            out.append({"exp": e, "level": level, "n": len(rs), "target": want,
                        "recall": round(hit / len(rs), 4), "pred_any_rust_pct": round(100 * any_rust / len(rs), 1),
                        "top_pred": max({r["pred"] for r in rs}, key=lambda c: sum(1 for r in rs if r["pred"] == c))})
    run.write_table("severity_s12", out)
    return out


def near_dup(run, res: Path, exp: str, splits_csv: Path, exps: list, th: float) -> dict:
    import numpy as np
    d = res / exp
    npz = d / "features.npz"
    if not npz.exists() and (d / "source_run.txt").exists():
        rid = (d / "source_run.txt").read_text(encoding="utf-8").strip()
        hits = list((env.root() / "runs" / rid).rglob(f"{exp}/features.npz"))
        npz = hits[0] if hits else npz
    if not npz.exists():
        run.warn(f"near_dup: no features for {exp}")
        return {}
    F = np.load(npz)
    with open(splits_csv, newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    split_names = ("train", "val", "test", "ext_test") + tuple(sorted({r["split"] for r in rows} -
                                                                      {"train", "val", "test", "ext_test"}))
    uids = {s: [r["uid"] for r in rows if r["split"] == s] for s in split_names}

    def norm(x):
        x = x.astype(np.float32)
        return x / np.maximum(np.linalg.norm(x, axis=1, keepdims=True), 1e-6)
    tr = norm(F["train_X"])
    if len(uids["train"]) != len(tr):
        run.warn(f"near_dup: train uid/feature mismatch {len(uids['train'])} vs {len(tr)}")
        return {}
    cosmap, summ = {}, {}
    for s in ("test", "ext_test", "ext2", "test_new"):
        if f"{s}_X" not in F.files or len(uids.get(s, [])) != len(F[f"{s}_X"]):
            continue
        q = norm(F[f"{s}_X"])
        best = np.concatenate([(q[i:i + 512] @ tr.T).max(1) for i in range(0, len(q), 512)])
        cosmap.update(dict(zip(uids[s], best.tolist())))
        summ[s] = {"n": int(len(q)), "median_max_cos": round(float(np.median(best)), 4),
                   f"pct_above_{th}": round(100 * float((best > th).mean()), 2)}
    effect = []
    for e in exps:
        for g, rs in _groups(_preds(res, e)).items():
            keep = [r for r in rs if cosmap.get(r["uid"], 0.0) <= th]
            if not rs or not keep:
                continue
            pres = sorted({r["label"] for r in rs})
            effect.append({"exp": e, "set": g, "n_all": len(rs), "n_kept": len(keep),
                           "f1_all": round(macro_f1([r["label"] for r in rs], [r["pred"] for r in rs], pres), 4),
                           f"f1_cos_le_{th}": round(macro_f1([r["label"] for r in keep], [r["pred"] for r in keep],
                                                             sorted({r["label"] for r in keep})), 4)})
    run.write_table("near_dup_effect", effect)
    run.save_json("near_dup.json", {"exp": exp, "threshold": th, **summ})
    return summ


def repro(run, res: Path, exps: list) -> list:
    out = []
    for e in exps:
        f = res / e / "metrics.json"
        if not f.exists():
            continue
        m = json.loads(f.read_text(encoding="utf-8"))
        if m.get("kind") != "evaluate":
            continue
        out.append({"exp": e, "weights_exp": m.get("weights_exp"),
                    **{f"{s}_original": (m.get("original") or {}).get(s) for s in ("test", "ext_test")},
                    **{f"{s}_now": (m.get(s) or {}).get("macro_f1") for s in ("test", "ext_test")},
                    **{f"{s}_delta": (m.get("reproduction_delta") or {}).get(s) for s in ("test", "ext_test")}})
    run.write_table("reproduction", out)
    return out


def figure(run, rows: list, pairs_show: list) -> None:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    sets = sorted({r["set"] for r in rows if r["set"].startswith("ext2:")}) + ["ext_test", "test"]
    look = {(r["exp"], r["set"]): r["macro_f1"] for r in rows}
    fig, axs = plt.subplots(1, len(pairs_show), figsize=(5.5 * len(pairs_show), 3.6), squeeze=False)
    for ax, (old, new, title) in zip(axs[0], pairs_show):
        x = range(len(sets))
        ax.bar([i - 0.2 for i in x], [look.get((old, s), 0) for s in sets], 0.4, label=f"{old} (v1 data)", color="#257de0")
        ax.bar([i + 0.2 for i in x], [look.get((new, s), 0) for s in sets], 0.4, label=f"{new} (v2 data)", color="#f47230")
        ax.set_xticks(list(x)); ax.set_xticklabels([s.replace("ext2:", "") for s in sets], fontsize=8)
        ax.set_ylim(0, 1); ax.set_title(title, fontsize=10); ax.legend(fontsize=8, frameon=False)
        ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    run.save_fig(fig, "v1_vs_v2_by_source")
    plt.close(fig)


def run(run, spec: dict | None = None, results_dir: str | None = None) -> None:
    if superseded(run):
        return
    sp = {**DEFAULT_SPEC, **(spec or {})}
    root = env.root()
    res = Path(results_dir) if results_dir else root / "results"
    work = root / "data" / sp["work_name"]
    exps = [e for e in sp["exps"] if (res / e / "metrics.json").exists()]
    run.summary["experiments_found"] = exps
    run.summary["provenance"] = run.step("provenance", lambda: provenance(run, work, sp["old_sources"],
                                                                          sp["new_sources"]), stall_s=15 * 60)
    rows = by_source(run, res, exps)
    pairs_ = [p for p in sp["pairs"] if p[0] in exps and p[1] in exps]
    run.summary["v1_vs_v2"] = len(v1_vs_v2(run, res, pairs_))
    if (work / "v2_decisions.csv").exists():
        run.summary["severity_rows"] = len(severity(run, res, exps, work, sp["severity_source"]))
    sc = root / "data" / "packages" / sp["package"] / "splits.csv"
    if sp.get("near_dup_exp") in exps and sc.exists():
        run.summary["near_dup"] = near_dup(run, res, sp["near_dup_exp"], sc, exps, sp["near_dup_th"])
    run.summary["reproduction"] = repro(run, res, exps)
    try:
        figure(run, rows, [p for p in (("X06", "E26", "Expert DINOv2-L"), ("X22", "E28", "Lite EfficientNet-B0"))
                           if p[0] in exps and p[1] in exps])
    except Exception as ex:
        run.note(f"figure skipped: {ex!r}")
    out = root / "results" / sp["out_name"]
    out.mkdir(parents=True, exist_ok=True)
    import shutil
    for p in list(run.dir.rglob("*.csv")) + list(run.dir.rglob("*.png")) + list(run.dir.rglob("*.json")):
        if "state" not in p.parts and p.stat().st_size < 20_000_000:
            shutil.copy2(p, out / p.name)
    for f in ("dedup/source_overlap.csv", "v2_decisions.csv"):
        if (work / f).exists() and (work / f).stat().st_size < 20_000_000:
            shutil.copy2(work / f, out / Path(f).name)
    (out / "source_run.txt").write_text(run.id, encoding="utf-8")
    for r in rows:
        if r["exp"] in ("X06", "E26", "X22", "E28", "X01", "E27"):
            print(f"   {r['exp']:4s} {r['set']:12s} n={r['n']:5d} f1={r['macro_f1']} [{r['f1_ci']}] "
                  f"acc={r['accuracy']} (majority {r['majority_acc']})")
