"""Build site/data/results.js (window.SANABEL_DATA) from the Drive results.

Every number on the results page comes from this file, and every value here is computed
from a Drive artifact named in `provenance`. Run after new results land:

    python scripts/build_site_data.py [--root "G:/My Drive/Sanabel"]

Robust (d=0) audit numbers are recomputed here from the ledger + pairs: identical or
re-encoded copies only, the conservative figure we publish (docs/22 §14.1).
"""
from __future__ import annotations

import argparse
import collections
import csv
import gzip
import json
import shutil
import tempfile
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent

# licences checked with the Kaggle API on 2026-12-22 (docs/22 §4 A2)
SOURCES = {
    "S0": ("kareem0111985/preparing-graduation-project-data", "team notebook (upstream: public sources)", None),
    "S1": ("kushagra3204/wheat-plant-diseases", "CC0-1.0", True),
    "S2": ("freedomfighter1290/wheat-disease", "MIT", True),
    "S3": ("buffyhridoy/wheat-disease", "unknown", False),
    "S4": ("shadabhussain/cgiar-computer-vision-for-crop-disease", "unknown", False),
    "S5": ("olyadgetch/wheat-leaf-dataset", "copyright-authors", False),
    "S6": ("yasserhessein/wheat-disease-dataset-small", "other", False),
    "S8": ("jocelyndumlao/wheat-nitrogen-deficiency-and-leaf-rust-image", "CC0-1.0", True),
    "S10": ("sabaunnisa/wheat-rust-disease", "other", False),
}


def _csv(path: Path):
    op = gzip.open if path.suffix == ".gz" else open
    with op(path, "rt", newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _local(path: Path, tmp: Path) -> Path:
    """Drive for desktop can time out on big reads; copy once to local temp."""
    dst = tmp / path.name
    if not dst.exists():
        shutil.copy2(path, dst)
    return dst


def robust_audit(ledger, pairs, th: int = 0):
    ok = [r for r in ledger if r.get("status") == "ok" and r.get("cluster")]
    ki = {r["key"]: i for i, r in enumerate(ok)}
    par = list(range(len(ok)))

    def f(a):
        while par[a] != a:
            par[a] = par[par[a]]
            a = par[a]
        return a
    first = {}
    for i, r in enumerate(ok):
        if r["pixel_sha1"] in first:
            par[f(i)] = f(first[r["pixel_sha1"]])
        else:
            first[r["pixel_sha1"]] = i
    for p in pairs:
        if int(p["distance"]) <= th and p["key_a"] in ki and p["key_b"] in ki:
            a, b = f(ki[p["key_a"]]), f(ki[p["key_b"]])
            if a != b:
                par[max(a, b)] = min(a, b)
    root = [f(i) for i in range(len(ok))]
    members = collections.defaultdict(list)
    for i, rt in enumerate(root):
        members[rt].append(i)
    srcs = sorted({r["source"] for r in ok}, key=lambda s: int(s[1:]))
    per = []
    for s in srcs:
        ids = [i for i, r in enumerate(ok) if r["source"] == s]
        within = sum(1 for i in ids if sum(1 for j in members[root[i]] if ok[j]["source"] == s) > 1)
        cross = sum(1 for i in ids if any(ok[j]["source"] != s for j in members[root[i]]))
        per.append({"source": s, "readable": len(ids), "within_pct": round(100 * within / len(ids), 1),
                    "cross_pct": round(100 * cross / len(ids), 1)})
    clusters_of = {s: {root[i] for i, r in enumerate(ok) if r["source"] == s} for s in srcs}
    overlap = [[len(clusters_of[a] & clusters_of[b]) for b in srcs] for a in srcs]
    conf_cl, conf_img = 0, 0
    for rt, m in members.items():
        labs = {ok[i]["label"] for i in m} - {"unmapped"}
        if len(labs) > 1:
            conf_cl += 1
            conf_img += len(m)
    return {"threshold": th, "readable": len(ok), "unique": len(members),
            "dup_pct": round(100 * (1 - len(members) / len(ok)), 1), "per_source": per,
            "overlap_sources": srcs, "overlap": overlap, "conflict_clusters": conf_cl, "conflict_images": conf_img}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--root", default="G:/My Drive/Sanabel")
    ap.add_argument("--package", default="sanabel-clean")
    a = ap.parse_args()
    root = Path(a.root)
    tmp = Path(tempfile.gettempdir()) / "sanabel_site_build"
    tmp.mkdir(exist_ok=True)
    work = root / "data" / "work"
    ledger = _csv(_local(work / "ledger.csv.gz", tmp))
    pairs = _csv(_local(work / "dedup" / "pairs.csv", tmp))
    data = {"built": datetime.now(timezone.utc).isoformat(timespec="minutes"), "provenance": {}}

    files = collections.Counter(r["source"] for r in ledger)
    data["sources"] = [{"id": s, "ref": ref, "license": lic, "redistributable": red, "files": files.get(s, 0)}
                       for s, (ref, lic, red) in SOURCES.items()]
    data["decisions_pipeline"] = dict(collections.Counter(r["decision"] for r in ledger))
    data["total_files"] = len(ledger)
    data["audit_d0"] = robust_audit(ledger, pairs, 0)
    data["provenance"]["audit"] = "data/work/ledger.csv.gz + data/work/dedup/pairs.csv (J0003_data_audit_20261222-022545)"

    sens = root / "results" / "analysis" / "dedup_sensitivity.json"
    if sens.exists():
        data["sensitivity"] = json.loads(sens.read_text(encoding="utf-8"))
        data["provenance"]["sensitivity"] = "results/analysis/dedup_sensitivity.json"

    pkg = root / "data" / "packages" / a.package
    if (pkg / "splits.csv").exists():
        rows = _csv(_local(pkg / "splits.csv", tmp))
        classes = json.loads((pkg / "classes.json").read_text(encoding="utf-8"))["classes"]
        tab = {c: collections.Counter(r["split"] for r in rows if r["label"] == c) for c in classes}
        data["benchmark"] = {"name": a.package, "classes": classes,
                             "splits": {c: {s: tab[c].get(s, 0) for s in ("train", "val", "test", "ext_test")}
                                        for c in classes},
                             "ext_source": sorted({r["source"] for r in rows if r["split"] == "ext_test"}),
                             "images": len(rows)}
        data["provenance"]["benchmark"] = f"data/packages/{a.package}/splits.csv"

    ph = root / "results" / "posthoc_b2"            # batch 2 posthoc covers E01..E24; fall back to batch 1
    if not (ph / "findings.json").exists():
        ph = root / "results" / "posthoc"
    b1 = root / "results" / "posthoc" / "cascade.csv"
    if b1.exists() and ph.name != "posthoc":
        data["cascade_b1"] = _csv(b1)
    if (ph / "findings.json").exists():
        data["findings"] = json.loads((ph / "findings.json").read_text(encoding="utf-8"))
        for name in ("results_ci", "mcnemar", "cascade", "corruptions", "selective_prediction"):
            hit = list(ph.glob(f"{name}*.csv"))
            if hit:
                data[name] = _csv(hit[0])
        data["provenance"]["results"] = f"results/{ph.name}/ (source run in source_run.txt)"
        data["results_dir"] = ph.name

    v2 = root / "results" / "posthoc_v2"           # batch 3: 18 sources, held-out countries (D-036)
    if (v2 / "ext2_by_source.csv").exists():
        data["v2"] = {
            "provenance": _csv(v2 / "provenance_v2.csv"),
            "by_source": [r for r in _csv(v2 / "ext2_by_source.csv") if r["set"] != "test_new"],
            "mcnemar": _csv(v2 / "v1_vs_v2_mcnemar.csv"),
            "severity": _csv(v2 / "severity_s12.csv"),
            "near_dup": json.loads((v2 / "near_dup.json").read_text(encoding="utf-8")),
        }
        data["provenance"]["v2"] = "results/posthoc_v2/ (source run in source_run.txt)"

    out = REPO / "site" / "data"
    out.mkdir(parents=True, exist_ok=True)
    (out / "results.js").write_text("window.SANABEL_DATA = " + json.dumps(data, ensure_ascii=False, indent=1) + ";\n",
                                    encoding="utf-8")
    d0 = data["audit_d0"]
    print(f"site/data/results.js: {data['total_files']} files, d0 unique {d0['unique']} ({d0['dup_pct']}% dup), "
          f"conflicts {d0['conflict_clusters']} clusters / {d0['conflict_images']} images, "
          f"benchmark={'yes' if 'benchmark' in data else 'no'}, results={'yes' if 'findings' in data else 'pending'}")


if __name__ == "__main__":
    main()
