"""analysis: CPU-only findings from the audit ledger (no GPU, minutes on Colab).

Steps (checkpointed):
  leakage      -> how leaky are the sources' OWN train/test folders, and a naive random split
  sources      -> per-source duplication, label mix, image statistics (the "fingerprint" evidence)
  pair_sheets  -> visual check of the near-duplicate detector: sample pairs per dHash distance,
                  plus pairs just above the threshold (what we did NOT merge)
Outputs: run tables/figures + Drive results/analysis/ (headline.json + csv).
Every number here is reproducible from data/work/ledger.csv.gz.
"""
from __future__ import annotations

import io
import json
import random
import shutil
import zipfile
from pathlib import Path

from .. import env
from ..queue_guard import superseded
from .data_audit import _manifest, _store, _read_csv, _write_csv

SPLITS = ("train", "val", "test")


def _ok_rows(ledger):
    return [r for r in ledger if r.get("status") == "ok" and r.get("cluster")]


def leakage(run, ledger, seeds=(0, 1, 2, 3, 4)) -> dict:
    ok = _ok_rows(ledger)
    # 1) the sources' own split folders (as published)
    per_src = []
    by_src: dict = {}
    for r in ok:
        by_src.setdefault(r["source"], []).append(r)
    for s, rows in sorted(by_src.items()):
        hints = {r["split_hint"] for r in rows} - {""}
        if "train" not in hints or not ({"test", "val"} & hints):
            continue
        train_cl = {r["cluster"] for r in rows if r["split_hint"] == "train"}
        train_px = {r["pixel_sha1"] for r in rows if r["split_hint"] == "train"}
        for part in ("val", "test"):
            ev = [r for r in rows if r["split_hint"] == part]
            if not ev:
                continue
            near = sum(1 for r in ev if r["cluster"] in train_cl)
            exact = sum(1 for r in ev if r["pixel_sha1"] in train_px)
            per_src.append({"source": s, "eval_split": part, "eval_images": len(ev),
                            "leaked_near_or_exact": near, "leaked_pct": round(100 * near / len(ev), 2),
                            "leaked_exact": exact, "exact_pct": round(100 * exact / len(ev), 2)})
    run.write_table("published_split_leakage", per_src)
    # 2) a naive per-image random 70/15/15 split of everything that was downloaded
    mapped = [r for r in ok if r["label"] not in ("unmapped",)]
    sims = []
    for sd in seeds:
        rng = random.Random(sd)
        idx = list(range(len(mapped)))
        rng.shuffle(idx)
        n = len(idx)
        test = idx[: int(0.15 * n)]
        train = idx[int(0.30 * n):]
        train_cl = {mapped[i]["cluster"] for i in train}
        leak = sum(1 for i in test if mapped[i]["cluster"] in train_cl)
        sims.append(100 * leak / max(1, len(test)))
    mean = sum(sims) / len(sims)
    sd = (sum((x - mean) ** 2 for x in sims) / max(1, len(sims) - 1)) ** 0.5
    naive = {"images": len(mapped), "seeds": len(seeds), "test_leaked_pct_mean": round(mean, 2),
             "test_leaked_pct_sd": round(sd, 2), "per_seed": [round(x, 2) for x in sims]}
    run.save_json("naive_split_leakage.json", naive)
    print(f"   naive random split: {mean:.1f}% ± {sd:.1f} of test images have a (near-)copy in train")
    for r in per_src:
        print(f"   {r['source']} published {r['eval_split']}: {r['leaked_pct']}% leaked "
              f"({r['leaked_near_or_exact']}/{r['eval_images']}, exact {r['exact_pct']}%)")
    return {"published": per_src, "naive_random": naive}


def sources(run, ledger) -> dict:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np
    ok = _ok_rows(ledger)
    cl_src: dict = {}
    for r in ok:
        cl_src.setdefault(r["cluster"], []).append(r["source"])
    rows, stats = [], {}
    srcs = sorted({r["source"] for r in ledger})
    for s in srcs:
        allr = [r for r in ledger if r["source"] == s]
        okr = [r for r in ok if r["source"] == s]
        within = sum(1 for r in okr if cl_src[r["cluster"]].count(s) > 1)
        cross = sum(1 for r in okr if len(set(cl_src[r["cluster"]])) > 1)
        kept = sum(1 for r in allr if r["decision"] == "keep")
        rows.append({"source": s, "files": len(allr), "readable": len(okr),
                     "in_within_source_dup_cluster": within, "within_pct": round(100 * within / max(1, len(okr)), 1),
                     "shares_cluster_with_other_source": cross, "cross_pct": round(100 * cross / max(1, len(okr)), 1),
                     "kept_unique": kept, "kept_pct": round(100 * kept / max(1, len(allr)), 1)})
        stats[s] = {k: np.array([float(r[k]) for r in okr if r.get(k) not in ("", None)])
                    for k in ("brightness", "contrast", "green_frac", "blur_var", "width")}
    run.write_table("source_duplication", rows)
    labels = sorted({r["label"] for r in ok})
    mix = [{"source": s, **{l: sum(1 for r in ok if r["source"] == s and r["label"] == l) for l in labels}}
           for s in srcs]
    run.write_table("source_label_mix", mix)
    # image-statistics fingerprint figure
    keys = [("brightness", "brightness (mean gray)"), ("green_frac", "green pixel fraction"),
            ("blur_var", "sharpness (Laplacian var, log10)"), ("width", "original width (px, log10)")]
    fig, axs = plt.subplots(1, 4, figsize=(18, 4))
    for ax, (k, title) in zip(axs, keys):
        data = [stats[s][k] for s in srcs]
        if k in ("blur_var", "width"):
            data = [np.log10(np.clip(d, 1e-3, None)) for d in data]
        ax.boxplot([d if len(d) else [0] for d in data], showfliers=False)
        ax.set_xticks(range(1, len(srcs) + 1), srcs, rotation=45)
        ax.set_title(title)
    fig.suptitle("Each public source has its own image 'fingerprint'")
    fig.tight_layout()
    run.save_fig(fig, "source_fingerprint_stats")
    plt.close(fig)
    # label mix heatmap
    m = np.array([[row[l] for l in labels] for row in mix], dtype=float)
    fig, ax = plt.subplots(figsize=(1.1 * len(labels) + 3, 0.5 * len(srcs) + 2))
    ax.imshow(np.log1p(m), cmap="Greens")
    ax.set_xticks(range(len(labels)), labels, rotation=45, ha="right")
    ax.set_yticks(range(len(srcs)), srcs)
    for i in range(len(srcs)):
        for j in range(len(labels)):
            if m[i, j]:
                ax.text(j, i, int(m[i, j]), ha="center", va="center", fontsize=7)
    ax.set_title("Readable images per source × label (before de-duplication)")
    fig.tight_layout()
    run.save_fig(fig, "source_label_mix")
    plt.close(fig)
    return {"duplication": rows, "labels": labels}


def _uid_index(work: Path) -> dict:
    idx = {}
    for cname in _manifest(work):
        z = _store(work) / "std" / f"std_{cname}.zip"
        with zipfile.ZipFile(z) as zf:
            for nm in zf.namelist():
                idx[nm[:-4]] = z
    return idx


def _img(idx, uid, side=200):
    from PIL import Image
    with zipfile.ZipFile(idx[uid]) as zf:
        im = Image.open(io.BytesIO(zf.read(f"{uid}.jpg"))).convert("RGB")
    im.thumbnail((side, side))
    return im


def pair_sheets(run, ledger, work: Path, per_bucket: int = 10, seed: int = 0) -> dict:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import numpy as np
    rng = random.Random(seed)
    by_key = {r["key"]: r for r in ledger}
    pairs = _read_csv(work / "dedup" / "pairs.csv")
    idx = _uid_index(work)
    buckets = {"d=0": (0, 0), "d=1-2": (1, 2), "d=3-4": (3, 4), "d=5-6": (5, 6)}
    chosen = {}
    for name, (lo, hi) in buckets.items():
        cand = [p for p in pairs if lo <= int(p["distance"]) <= hi
                and p["key_a"] in by_key and p["key_b"] in by_key]
        # prefer cross-source pairs: those are the surprising ones
        cross = [p for p in cand if p["source_a"] != p["source_b"]]
        pool = cross if len(cross) >= per_bucket else cand
        chosen[name] = [(p["key_a"], p["key_b"], int(p["distance"])) for p in rng.sample(pool, min(per_bucket, len(pool)))]
    # just above the threshold (7-10): NOT merged; shows what the threshold leaves apart
    ok = [r for r in ledger if r.get("status") == "ok" and r.get("dhash")]
    h = np.array([int(r["dhash"], 16) for r in ok], dtype=np.uint64)
    from .data_audit import _popcount64
    above = []
    for i in rng.sample(range(len(ok)), min(4000, len(ok))):
        d = _popcount64(h ^ h[i]).astype(np.int16)
        d[i] = 99
        j = np.nonzero((d >= 7) & (d <= 10))[0]
        if len(j):
            jj = int(rng.choice(list(j)))
            above.append((ok[i]["key"], ok[jj]["key"], int(d[jj])))
        if len(above) >= per_bucket:
            break
    chosen["d=7-10 (not merged)"] = above
    files = []
    for name, prs in chosen.items():
        if not prs:
            continue
        fig, axs = plt.subplots(len(prs), 2, figsize=(5, 2.3 * len(prs)))
        axs = np.atleast_2d(axs)
        for row, (a, b, dist) in enumerate(prs):
            for col, k in enumerate((a, b)):
                r = by_key[k]
                ax = axs[row, col]
                try:
                    ax.imshow(_img(idx, r["uid"]))
                except Exception:
                    ax.text(0.5, 0.5, "n/a", ha="center")
                ax.set_title(f"{r['source']} · {r['label']} · d={dist}", fontsize=7)
                ax.axis("off")
        fig.suptitle(f"near-duplicate check: {name}", fontsize=10)
        fig.tight_layout()
        fn = "pairs_" + name.split(" ")[0].replace("=", "").replace("-", "_")
        run.save_fig(fig, fn)
        plt.close(fig)
        files.append(fn)
    run.save_json("pair_samples.json", {k: v for k, v in chosen.items()})
    return {"sheets": files, "pairs_per_bucket": {k: len(v) for k, v in chosen.items()}}


def run(run, per_bucket: int = 10) -> None:
    if superseded(run):
        return
    root = env.root()
    work = root / "data" / "work"
    ledger = _read_csv(work / "ledger.csv.gz")
    out = root / "results" / "analysis"
    out.mkdir(parents=True, exist_ok=True)
    head = {"ledger_rows": len(ledger), "run_id": run.id}
    head["leakage"] = run.step("leakage", lambda: leakage(run, ledger), stall_s=15 * 60)
    head["sources"] = run.step("sources", lambda: sources(run, ledger), stall_s=15 * 60)
    head["pair_sheets"] = run.step("pair_sheets", lambda: pair_sheets(run, ledger, work, per_bucket),
                                   stall_s=20 * 60)
    (out / "headline.json").write_text(json.dumps(head, indent=1, ensure_ascii=False), encoding="utf-8")
    for f in list(run.dir.rglob("*.csv")) + list(run.dir.rglob("*.png")) + list(run.dir.rglob("*.json")):
        if f.stat().st_size < 20_000_000 and "state" not in f.parts:
            shutil.copy2(f, out / f.name)
    run.summary["headline"] = {"naive_leak_pct": head["leakage"]["naive_random"]["test_leaked_pct_mean"],
                               "published_splits_checked": len(head["leakage"]["published"])}
