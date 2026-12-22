"""posthoc: CPU analyses of a finished training batch, from results/<exp>/preds_*.csv + metrics.json.

No GPU, no weights. Everything is recomputed from per-image predictions, so every number
in the paper/page traces back to a CSV row.

  table        main results table with 95% bootstrap CIs (macro-F1, accuracy) for test / ext_test
  mcnemar      paired significance between chosen model pairs (same images)
  size_curve   RQ1: params vs macro-F1 (test and ext_test) + latency
  calibration  reliability diagrams + risk-coverage curves (selective prediction)
  cascade      small model first, expert only when the small one is unsure: F1 vs expert calls
  findings     inflation (naive vs clean), source fingerprint, border-only, data efficiency,
               team-data baseline (restricted to its own classes), corruptions
"""
from __future__ import annotations

import csv
import json
import math
import random
from pathlib import Path

from .. import env
from ..queue_guard import superseded


# ------------------------------------------------------------------ io
def _load(res: Path, exp: str):
    d = res / exp
    m = json.loads((d / "metrics.json").read_text(encoding="utf-8")) if (d / "metrics.json").exists() else None
    preds = {}
    for s in ("val", "test", "ext_test"):
        f = d / f"preds_{s}.csv"
        if f.exists():
            with open(f, newline="", encoding="utf-8") as fh:
                preds[s] = list(csv.DictReader(fh))
    return m, preds


def _classes(rows):
    return [k[2:] for k in rows[0] if k.startswith("p_")] if rows else []


# ------------------------------------------------------------------ metrics
def macro_f1(y, p, classes):
    f1s = []
    for c in classes:
        tp = sum(1 for a, b in zip(y, p) if a == c and b == c)
        fp = sum(1 for a, b in zip(y, p) if a != c and b == c)
        fn = sum(1 for a, b in zip(y, p) if a == c and b != c)
        if tp + fn == 0:
            continue
        pr = tp / (tp + fp) if tp + fp else 0.0
        rc = tp / (tp + fn)
        f1s.append(2 * pr * rc / (pr + rc) if pr + rc else 0.0)
    return sum(f1s) / len(f1s) if f1s else 0.0


def accuracy(y, p):
    return sum(1 for a, b in zip(y, p) if a == b) / max(1, len(y))


def bootstrap(y, p, classes, n=1000, seed=0):
    """95% percentile CIs of macro-F1 and accuracy (vectorised confusion matrices)."""
    import numpy as np
    k = len(classes)
    ci = {c: i for i, c in enumerate(classes)}
    yy = np.array([ci.get(v, -1) for v in y]); pp = np.array([ci.get(v, -1) for v in p])
    keep = yy >= 0
    yy, pp = yy[keep], np.where(pp[keep] >= 0, pp[keep], k)       # unknown prediction -> extra column
    rng = np.random.default_rng(seed)
    f, a = np.empty(n), np.empty(n)
    for b in range(n):
        s = rng.integers(0, len(yy), len(yy))
        cm = np.bincount(yy[s] * (k + 1) + pp[s], minlength=k * (k + 1)).reshape(k, k + 1)
        tp = np.diag(cm[:, :k]).astype(float)
        sup = cm.sum(1); pred = cm[:, :k].sum(0)
        prec = np.divide(tp, pred, out=np.zeros(k), where=pred > 0)
        rec = np.divide(tp, sup, out=np.zeros(k), where=sup > 0)
        f1 = np.divide(2 * prec * rec, prec + rec, out=np.zeros(k), where=(prec + rec) > 0)
        f[b] = f1[sup > 0].mean() if (sup > 0).any() else 0.0
        a[b] = tp.sum() / len(s)
    return (float(np.percentile(f, 2.5)), float(np.percentile(f, 97.5))), \
        (float(np.percentile(a, 2.5)), float(np.percentile(a, 97.5)))

def mcnemar(y, pa, pb):
    """Exact two-sided McNemar (binomial on discordant pairs); normal approx above 500."""
    b = sum(1 for t, x, z in zip(y, pa, pb) if x == t and z != t)
    c = sum(1 for t, x, z in zip(y, pa, pb) if x != t and z == t)
    n = b + c
    if n == 0:
        return b, c, 1.0
    if n <= 500:
        k = min(b, c)
        p = 2 * sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n
    else:
        z = (abs(b - c) - 1) / math.sqrt(n)
        p = math.erfc(z / math.sqrt(2))
    return b, c, min(1.0, p)


def restrict(rows, classes):
    """Re-decide among a subset of classes (argmax over those probabilities only)."""
    out = []
    for r in rows:
        if r["label"] not in classes:
            continue
        best = max(classes, key=lambda c: float(r.get(f"p_{c}", 0)))
        out.append((r["label"], best))
    return [a for a, _ in out], [b for _, b in out]


# ------------------------------------------------------------------ steps
def table(run, res, exps):
    rows = []
    for e in exps:
        m, P = _load(res, e)
        if not m:
            continue
        row = {"exp": e, "model": m.get("model") or m.get("backbone"), "kind": m.get("kind"),
               "params_m": round((m.get("params") or 0) / 1e6, 2), "train_images": m.get("train_images"),
               "classes": len(m.get("classes") or []), "temperature": m.get("temperature"),
               "bs1_ms": (m.get("latency") or {}).get("bs1_ms"), "onnx_mb": m.get("onnx_mb")}
        for s in ("test", "ext_test"):
            if s not in P or not P[s]:
                continue
            cls = _classes(P[s])
            y = [r["label"] for r in P[s]]
            p = [r["pred"] for r in P[s]]
            (flo, fhi), (alo, ahi) = bootstrap(y, p, cls)
            row.update({f"{s}_n": len(y), f"{s}_f1": round(macro_f1(y, p, cls), 4),
                        f"{s}_f1_ci": f"{flo:.3f}-{fhi:.3f}", f"{s}_acc": round(accuracy(y, p), 4),
                        f"{s}_acc_ci": f"{alo:.3f}-{ahi:.3f}", f"{s}_ece": (m.get(s) or {}).get("ece")})
        rows.append(row)
    run.write_table("results_ci", rows)
    return rows


def pairs(run, res, pairs_):
    out = []
    for a, b in pairs_:
        _, Pa = _load(res, a)
        _, Pb = _load(res, b)
        for s in ("test", "ext_test"):
            if s not in Pa or s not in Pb:
                continue
            A = {r["uid"]: r for r in Pa[s]}
            B = {r["uid"]: r for r in Pb[s]}
            common = [u for u in A if u in B]
            if not common:
                continue
            y = [A[u]["label"] for u in common]
            bb, cc, p = mcnemar(y, [A[u]["pred"] for u in common], [B[u]["pred"] for u in common])
            out.append({"a": a, "b": b, "split": s, "n": len(common), "a_right_b_wrong": bb,
                        "a_wrong_b_right": cc, "p_value": round(p, 6), "significant_0.05": p < 0.05})
    run.write_table("mcnemar", out)
    return out


def size_curve(run, rows, include):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    pts = [r for r in rows if r["exp"] in include and r.get("params_m") and r.get("test_f1") is not None]
    if not pts:
        return {}
    fig, ax = plt.subplots(1, 2, figsize=(12, 4.2))
    for r in pts:
        for i, s in enumerate(("test", "ext_test")):
            if r.get(f"{s}_f1") is None:
                continue
            ax[i].scatter(r["params_m"], r[f"{s}_f1"], s=40)
            ax[i].annotate(r["exp"], (r["params_m"], r[f"{s}_f1"]), fontsize=8, xytext=(4, 3),
                           textcoords="offset points")
    for i, s in enumerate(("internal test", "unseen source (ext_test)")):
        ax[i].set_xscale("log"); ax[i].set_xlabel("parameters (millions, log)"); ax[i].set_ylabel("macro-F1")
        ax[i].set_title(s); ax[i].grid(alpha=.3)
    fig.suptitle("RQ1: does a bigger model help?")
    fig.tight_layout()
    run.save_fig(fig, "size_curve")
    plt.close(fig)
    return {"points": [(r["exp"], r["params_m"], r.get("test_f1"), r.get("ext_test_f1")) for r in pts]}


def calibration(run, res, exps):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    out = {}
    fig, ax = plt.subplots(1, 2, figsize=(12, 4.5))
    for e in exps:
        _, P = _load(res, e)
        rows = P.get("test")
        if not rows:
            continue
        conf = [float(r["conf"]) for r in rows]
        ok = [r["label"] == r["pred"] for r in rows]
        bins = [i / 10 for i in range(11)]
        xs, ys = [], []
        for lo, hi in zip(bins[:-1], bins[1:]):
            m = [o for c, o in zip(conf, ok) if lo < c <= hi]
            if m:
                xs.append((lo + hi) / 2); ys.append(sum(m) / len(m))
        ax[0].plot(xs, ys, marker="o", label=e)
        order = sorted(range(len(rows)), key=lambda i: -conf[i])
        cov, acc, rc = [], [], []
        right = 0
        for k, i in enumerate(order, 1):
            right += ok[i]
            if k % max(1, len(order) // 50) == 0 or k == len(order):
                cov.append(k / len(order)); acc.append(right / k)
        ax[1].plot(cov, acc, label=e)
        a90 = next((a for c, a in zip(cov, acc) if c >= 0.9), acc[-1])
        out[e] = {"acc_at_full": round(acc[-1], 4), "acc_at_90pct_coverage": round(a90, 4)}
    ax[0].plot([0, 1], [0, 1], "k--", lw=.8); ax[0].set_xlabel("confidence"); ax[0].set_ylabel("accuracy")
    ax[0].set_title("reliability (after temperature scaling)")
    ax[1].set_xlabel("coverage (answer only the most confident x%)"); ax[1].set_ylabel("accuracy")
    ax[1].set_title("risk-coverage: knowing when it doesn't know")
    for a in ax:
        a.legend(fontsize=7); a.grid(alpha=.3)
    fig.tight_layout()
    run.save_fig(fig, "calibration_risk_coverage")
    plt.close(fig)
    run.write_table("selective_prediction", [{"exp": k, **v} for k, v in out.items()])
    return out


def cascade(run, res, small, expert):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    ms, Ps = _load(res, small)
    me, Pe = _load(res, expert)
    if not ms or not me:
        return {}
    ls = (ms.get("latency") or {}).get("bs1_ms") or 1.0
    le = (me.get("latency") or {}).get("bs1_ms") or 10.0
    out = {}
    fig, ax = plt.subplots(figsize=(6.5, 4.5))
    for s in ("test", "ext_test"):
        if s not in Ps or s not in Pe:
            continue
        E = {r["uid"]: r for r in Pe[s]}
        rows = [r for r in Ps[s] if r["uid"] in E]
        cls = _classes(rows)
        y = [r["label"] for r in rows]
        curve = []
        for tau in [0, .5, .6, .7, .8, .85, .9, .93, .95, .97, .98, .99, 1.01]:
            pred, calls = [], 0
            for r in rows:
                if float(r["conf"]) >= tau:
                    pred.append(r["pred"])
                else:
                    pred.append(E[r["uid"]]["pred"]); calls += 1
            frac = calls / max(1, len(rows))
            curve.append({"split": s, "threshold": tau, "expert_calls_pct": round(100 * frac, 1),
                          "macro_f1": round(macro_f1(y, pred, cls), 4),
                          "relative_cost": round((ls + frac * le) / le, 3)})
        out[s] = curve
        ax.plot([c["expert_calls_pct"] for c in curve], [c["macro_f1"] for c in curve], marker=".", label=s)
    ax.set_xlabel("% of images sent to the expert"); ax.set_ylabel("macro-F1")
    ax.set_title(f"cascade: {small} first, {expert} only when unsure")
    ax.grid(alpha=.3); ax.legend()
    fig.tight_layout()
    run.save_fig(fig, "cascade")
    plt.close(fig)
    run.write_table("cascade", [c for v in out.values() for c in v])
    return {"small": small, "expert": expert, "latency_ms": {"small": ls, "expert": le}}


def findings(run, res, rows, spec):
    by = {r["exp"]: r for r in rows}
    f = {}
    g = lambda e, k: (by.get(e) or {}).get(k)
    if spec.get("naive") and spec.get("clean"):
        n, c = spec["naive"], spec["clean"]
        f["inflation"] = {"naive_exp": n, "clean_exp": c,
                          "naive_reported_test_f1": g(n, "test_f1"), "naive_unseen_source_f1": g(n, "ext_test_f1"),
                          "clean_test_f1": g(c, "test_f1"), "clean_unseen_source_f1": g(c, "ext_test_f1")}
        if g(n, "test_f1") is not None and g(n, "ext_test_f1") is not None:
            f["inflation"]["naive_gap_pts"] = round(100 * (g(n, "test_f1") - g(n, "ext_test_f1")), 2)
        if g(c, "test_f1") is not None and g(c, "ext_test_f1") is not None:
            f["inflation"]["clean_gap_pts"] = round(100 * (g(c, "test_f1") - g(c, "ext_test_f1")), 2)
    for k in ("fingerprint", "fingerprint_healthy", "border_only"):
        e = spec.get(k)
        if e and by.get(e):
            f[k] = {"exp": e, "test_f1": g(e, "test_f1"), "test_acc": g(e, "test_acc"), "classes": g(e, "classes"),
                    "chance_acc": round(1 / max(1, g(e, "classes") or 1), 4)}
            # honest baselines: always predicting the most frequent test label, and its macro-F1
            _, P = _load(res, e)
            labs = [r["label"] for r in P.get("test", [])]
            if labs:
                from collections import Counter
                top, cnt = Counter(labs).most_common(1)[0]
                ncls = len(set(labs))
                f[k].update({"test_n": len(labs), "test_label_counts": dict(Counter(labs)),
                             "majority_acc": round(cnt / len(labs), 4),
                             "majority_macro_f1": round((2 * cnt / (cnt + len(labs))) / ncls, 4),
                             "beats_majority_acc": (g(e, "test_acc") or 0) > cnt / len(labs)})
    if spec.get("efficiency"):
        pts = [(frac, e, g(e, "train_images"), g(e, "test_f1"), g(e, "ext_test_f1"))
               for frac, e in spec["efficiency"] if by.get(e)]
        f["data_efficiency"] = [{"train_frac": a, "exp": b, "train_images": c, "test_f1": d, "ext_test_f1": x}
                                for a, b, c, d, x in pts]
        if pts:
            import matplotlib
            matplotlib.use("Agg")
            import matplotlib.pyplot as plt
            fig, ax = plt.subplots(figsize=(6.5, 4.2))
            for i, lab in ((3, "internal test"), (4, "unseen source")):
                q = [(p[2], p[i]) for p in pts if p[i] is not None]
                ax.plot([a for a, _ in q], [b for _, b in q], marker="o", label=lab)
            ax.set_xscale("log"); ax.set_xlabel("training images (log)"); ax.set_ylabel("macro-F1")
            ax.set_title("how many images are enough?"); ax.grid(alpha=.3); ax.legend()
            fig.tight_layout(); run.save_fig(fig, "data_efficiency"); plt.close(fig)
    if spec.get("team") and spec.get("clean"):
        t, c = spec["team"], spec["clean"]
        _, Pt = _load(res, t)
        _, Pc = _load(res, c)
        team_cls = _classes(Pt.get("test", []))
        comp = {"team_exp": t, "merged_exp": c, "classes": team_cls}
        for s in ("test", "ext_test"):
            if s in Pt and s in Pc and team_cls:
                for name, P in (("team", Pt), ("merged", Pc)):
                    y, p = restrict(P[s], team_cls)
                    comp[f"{name}_{s}_f1"] = round(macro_f1(y, p, team_cls), 4)
                    comp[f"{s}_n"] = len(y)
                # team model on images from OTHER sources only (its real generalization)
                other = [r for r in Pt[s] if r.get("source") != "S0"]
                y, p = restrict(other, team_cls)
                comp[f"team_{s}_other_sources_f1"] = round(macro_f1(y, p, team_cls), 4) if y else None
                comp[f"team_{s}_other_sources_n"] = len(y)   # tiny n => do not interpret
        f["team_baseline"] = comp
    corr = []
    for e in spec.get("corruption_exps", []):
        m, _ = _load(res, e)
        if m and m.get("corruptions"):
            corr.append({"exp": e, "clean_test_f1": (m.get("test") or {}).get("macro_f1"),
                         **{k: v.get("macro_f1") for k, v in m["corruptions"].items()}})
    if corr:
        run.write_table("corruptions", corr)
        f["corruptions"] = corr
    run.save_json("findings.json", f)
    return f


def residual_leakage(run, res, exp, splits_csv, thresholds=(0.90, 0.95, 0.98), effect_exps=(), effect_th=0.95):
    """Embedding check of OUR clean split: for every test / ext_test image, cosine similarity
    of its frozen-backbone feature to the nearest TRAIN image. dHash only catches pixel-level
    copies; this catches crops / re-shoots too. Pairs above 0.98 are shown for a visual check."""
    import numpy as np
    d = res / exp
    npz = d / "features.npz"
    if not npz.exists() and (d / "source_run.txt").exists():
        rid = (d / "source_run.txt").read_text(encoding="utf-8").strip()
        hits = list((env.root() / "runs" / rid).rglob(f"{exp}/features.npz"))
        npz = hits[0] if hits else npz
    if not npz.exists() or not Path(splits_csv).exists():
        run.warn(f"residual_leakage: features or splits missing for {exp}")
        return {}
    F = np.load(npz)
    with open(splits_csv, newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    uids = {s: [r["uid"] for r in rows if r["split"] == s] for s in ("train", "val", "test", "ext_test")}

    def norm(x):
        x = x.astype(np.float32)
        return x / np.maximum(np.linalg.norm(x, axis=1, keepdims=True), 1e-6)
    tr = norm(F["train_X"])
    if len(uids["train"]) != len(tr):
        run.warn(f"residual_leakage: train uid/feature count mismatch {len(uids['train'])} vs {len(tr)}")
        return {}
    out, top, cosmap = {}, [], {}
    for s in ("test", "ext_test"):
        if f"{s}_X" not in F.files:
            continue
        q = norm(F[f"{s}_X"])
        best, arg = np.empty(len(q)), np.empty(len(q), dtype=int)
        for i in range(0, len(q), 512):
            sim = q[i:i + 512] @ tr.T
            arg[i:i + 512] = sim.argmax(1)
            best[i:i + 512] = sim.max(1)
        out[s] = {"n": int(len(q)), "median_max_cos": round(float(np.median(best)), 4),
                  **{f"pct_above_{t}": round(100 * float((best > t).mean()), 2) for t in thresholds}}
        su = uids[s] if len(uids[s]) == len(q) else [""] * len(q)
        cosmap.update({u: float(b) for u, b in zip(su, best) if u})
        for i in np.argsort(-best)[:6]:
            top.append({"split": s, "uid": su[i], "train_uid": uids["train"][arg[i]], "cos": round(float(best[i]), 4)})
    # effect on the reported numbers: macro-F1 on all images vs. without images that have a near-copy in train
    effect = []
    for e in effect_exps:
        _, P = _load(res, e)
        for s in ("test", "ext_test"):
            rs = P.get(s) or []
            if not rs or not cosmap:
                continue
            cls = _classes(rs)
            keep = [r for r in rs if cosmap.get(r["uid"], 0.0) <= effect_th]
            effect.append({"exp": e, "split": s, "n_all": len(rs),
                           "f1_all": round(macro_f1([r["label"] for r in rs], [r["pred"] for r in rs], cls), 4),
                           "n_kept": len(keep), f"f1_cos_le_{effect_th}": round(
                               macro_f1([r["label"] for r in keep], [r["pred"] for r in keep], cls), 4)})
    if effect:
        run.write_table(f"residual_leakage_effect_{exp}", effect)
    run.save_json(f"residual_leakage_{exp}.json", {"exp": exp, **out, "top_pairs": top, "effect": effect})
    run.write_table(f"residual_leakage_top_pairs_{exp}", top)
    try:                                              # visual check of the most similar pairs
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        from .analysis import _img, _uid_index
        idx = _uid_index(env.root() / "data" / "work")
        fig, axs = plt.subplots(len(top), 2, figsize=(5, 2.3 * len(top)))
        axs = np.atleast_2d(axs)
        for k, tp in enumerate(top):
            for c, u in enumerate((tp["uid"], tp["train_uid"])):
                axs[k, c].imshow(_img(idx, u))
                axs[k, c].axis("off")
                axs[k, c].set_title(f"{tp['split'] if c == 0 else 'train'} · cos={tp['cos']}", fontsize=7)
        fig.tight_layout()
        run.save_fig(fig, f"residual_leakage_pairs_{exp}")
        plt.close(fig)
    except Exception as ex:
        run.note(f"residual_leakage: no image sheet ({ex!r})")
    print(f"   residual leakage ({exp}): {out}")
    return out


DEFAULT_SPEC = {
    "exps": ["E01", "E02", "E03", "E04", "E05", "E06", "E07", "E08", "E09", "E10", "E11", "E12", "E13", "E14",
             "E15", "E16", "E17", "E18"],
    "size_curve": ["E10", "E09", "E08", "E07", "E01", "E05", "E06"],
    "calibration": ["E01", "E05", "E06", "E07", "E09"],
    "pairs": [["E06", "E01"], ["E06", "E05"], ["E07", "E08"], ["E09", "E10"], ["E07", "E06"], ["E01", "E11"]],
    "cascade": {"small": "E07", "expert": "E06"},
    "naive": "E11", "clean": "E01", "fingerprint": "E12", "fingerprint_healthy": "E13", "border_only": "E14",
    "efficiency": [[0.1, "E15"], [0.25, "E16"], [0.5, "E17"], [1.0, "E01"]], "team": "E18",
    "corruption_exps": ["E01", "E05", "E06", "E07", "E08", "E09", "E10"],
    "leak_exps": ["E04", "E02"], "splits_csv": "data/packages/sanabel-clean/splits.csv",
    "effect_exps": ["E01", "E05", "E06", "E07", "E08", "E09", "E10"],
    "out_name": "posthoc",
}


def run(run, spec: dict | None = None, results_dir: str | None = None) -> None:
    if superseded(run):
        return
    sp = {**DEFAULT_SPEC, **(spec or {})}
    res = Path(results_dir) if results_dir else env.root() / "results"
    exps = [e for e in sp["exps"] if (res / e / "metrics.json").exists()]
    run.summary["experiments_found"] = exps
    rows = table(run, res, exps)
    run.summary["mcnemar"] = len(pairs(run, res, [p for p in sp["pairs"] if p[0] in exps and p[1] in exps]))
    size_curve(run, rows, sp["size_curve"])
    run.summary["selective"] = calibration(run, res, [e for e in sp["calibration"] if e in exps])
    cs = sp.get("cascade") or {}
    if cs.get("small") in exps and cs.get("expert") in exps:
        run.summary["cascade"] = cascade(run, res, cs["small"], cs["expert"])
    f = findings(run, res, rows, sp)
    for le in sp.get("leak_exps", []):
        if le in exps:
            sc = Path(sp["splits_csv"])
            run.summary[f"residual_leakage_{le}"] = residual_leakage(
                run, res, le, sc if sc.is_absolute() else env.root() / sc,
                effect_exps=[e for e in sp.get("effect_exps", []) if e in exps] if le == sp["leak_exps"][0] else ())
    out = env.root() / "results" / sp.get("out_name", "posthoc")
    out.mkdir(parents=True, exist_ok=True)
    import shutil
    for p in list(run.dir.rglob("*.csv")) + list(run.dir.rglob("*.png")) + list(run.dir.rglob("*.json")):
        if "state" not in p.parts and p.stat().st_size < 20_000_000:
            shutil.copy2(p, out / p.name)
    (out / "source_run.txt").write_text(run.id, encoding="utf-8")
    for r in rows:
        print(f"   {r['exp']:4s} test_f1={r.get('test_f1')} [{r.get('test_f1_ci')}] "
              f"ext_f1={r.get('ext_test_f1')} [{r.get('ext_test_f1_ci')}] params={r['params_m']}M")
    if f.get("inflation"):
        print("   inflation:", f["inflation"])
