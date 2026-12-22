"""package: final classes + leak-free split + a private Kaggle dataset for training.

Input: the data_audit ledger (data/work/ledger.csv.gz) and standardized images
(data/work/std/*.zip). Only `keep` rows are used (one representative per
near-duplicate cluster), so splitting representatives cannot leak near-duplicates.

Splits:
  - ext_test: every kept image of `ext_sources` (never seen in training) — the
    leave-source-out generalization test (RQ6).
  - train / val / test: stratified by label x source from the remaining images.
Classes below `min_per_class` (in train+val+test) are dropped and reported.

Output (Drive data/packages/<name>/ + a private Kaggle dataset <user>/<name>):
  images.zip   <uid>.jpg, long side `train_side` px (default 512, JPEG q92)
  splits.csv   uid, label, split, source, relpath
  classes.json ordered class list + counts
  manifest.json params, counts, sha256 of images.zip
"""
from __future__ import annotations

import csv
import gzip
import hashlib
import io
import json
import random
import shutil
import time
import zipfile
from pathlib import Path

from .. import env, kaggle_bridge
from ..queue_guard import superseded
from .data_audit import _manifest, _store, _read_csv, _write_csv, _sha256, copy_hb


def _choose(run, work: Path, label_overrides: dict, drop_labels: list, min_per_class: int,
            ext_sources: list, val_frac: float, test_frac: float, seed: int) -> dict:
    ledger = _read_csv(work / "ledger.csv.gz")
    rows = []
    for r in ledger:
        lab = label_overrides.get(f"{r['source']}/{r['folder_label']}", r["label"])
        if r["decision"] not in ("keep", "hold:unmapped_label"):
            continue
        if lab in ("unmapped", "drop", "conflict") or lab in drop_labels:
            continue
        rows.append({"uid": r["uid"], "label": lab, "source": r["source"], "relpath": r["relpath"]})
    ext = [r for r in rows if r["source"] in ext_sources]
    pool = [r for r in rows if r["source"] not in ext_sources]
    counts: dict = {}
    for r in pool:
        counts[r["label"]] = counts.get(r["label"], 0) + 1
    classes = sorted(l for l, c in counts.items() if c >= min_per_class)
    dropped = {l: c for l, c in counts.items() if c < min_per_class}
    rng = random.Random(seed)
    strata: dict = {}
    for r in pool:
        if r["label"] in classes:
            strata.setdefault((r["label"], r["source"]), []).append(r)
    out = []
    for key in sorted(strata):
        g = sorted(strata[key], key=lambda r: r["uid"])
        rng.shuffle(g)
        n = len(g)
        n_test = round(n * test_frac)
        n_val = round(n * val_frac)
        if n >= 3:                      # every stratum of 3+ images gets val and test
            n_test, n_val = max(1, n_test), max(1, n_val)
        for i, r in enumerate(g):
            r["split"] = "test" if i < n_test else ("val" if i < n_test + n_val else "train")
            out.append(r)
    for r in ext:
        if r["label"] in classes:
            r["split"] = "ext_test"
            out.append(r)
    table = {}
    for r in out:
        table.setdefault(r["label"], {}).setdefault(r["split"], 0)
        table[r["label"]][r["split"]] += 1
    rows_t = [{"label": l, **{s: table[l].get(s, 0) for s in ("train", "val", "test", "ext_test")}}
              for l in classes]
    run.write_table("split_counts", rows_t)
    _write_csv(work.parent / "packages" / "_last_splits.csv", out)
    return {"rows": out, "classes": classes, "dropped_classes": dropped, "counts": rows_t}


def _choose_naive(run, work: Path, classes_from: str, val_frac: float, test_frac: float, seed: int) -> dict:
    """The split most published work uses: every downloaded image (duplicates included,
    folder labels as given), shuffled per image. Same classes and the SAME ext_test images
    as the clean package, and no ext_test cluster in the pool, so ext_test stays a fair
    yardstick for both. Used to measure how much a naive split inflates the scores."""
    clean_dir = env.root() / "data" / "packages" / classes_from
    classes = json.loads((clean_dir / "classes.json").read_text(encoding="utf-8"))["classes"]
    clean_rows = _read_csv(clean_dir / "splits.csv")
    ext_uids = {r["uid"] for r in clean_rows if r["split"] == "ext_test"}
    ledger = _read_csv(work / "ledger.csv.gz")
    by_uid = {r["uid"]: r for r in ledger}
    ext_clusters = {by_uid[u]["cluster"] for u in ext_uids if u in by_uid and by_uid[u].get("cluster")}
    ext_sources = sorted({r["source"] for r in clean_rows if r["split"] == "ext_test"})
    pool = [r for r in ledger if r.get("status") == "ok" and r["label"] in classes
            and r["source"] not in ext_sources and r.get("cluster") not in ext_clusters]
    rng = random.Random(seed)
    out = []
    for lab in classes:
        g = sorted((r for r in pool if r["label"] == lab), key=lambda r: r["uid"])
        rng.shuffle(g)
        n_test, n_val = round(len(g) * test_frac), round(len(g) * val_frac)
        for i, r in enumerate(g):
            out.append({"uid": r["uid"], "label": lab, "source": r["source"], "relpath": r["relpath"],
                        "split": "test" if i < n_test else ("val" if i < n_test + n_val else "train")})
    for r in clean_rows:
        if r["split"] == "ext_test":
            out.append({k: r[k] for k in ("uid", "label", "source", "relpath", "split")})
    table = {}
    for r in out:
        table.setdefault(r["label"], {}).setdefault(r["split"], 0)
        table[r["label"]][r["split"]] += 1
    rows_t = [{"label": l, **{s: table.get(l, {}).get(s, 0) for s in ("train", "val", "test", "ext_test")}}
              for l in classes]
    run.write_table("split_counts", rows_t)
    _write_csv(work.parent / "packages" / "_last_splits.csv", out)
    return {"rows": out, "classes": classes, "dropped_classes": {}, "counts": rows_t, "mode": "naive"}


def _choose_v2(run, work: Path, base_package: str, heldout_sources: list, pool_sources: list,
               val_frac: float, test_frac: float, seed: int) -> dict:
    """Audit v2 package (D-036). The base package (sanabel-clean) is kept exactly as it was:
    same classes, same train/val/test/ext_test rows. New sources only ADD rows, and only
    images whose near-duplicate cluster (audit v2, all sources) holds no image of any
    earlier source, whatever that image's decision was:
      heldout_sources -> split 'ext2' (never trained on; one image per cluster; a cluster
                         shared with any other source is dropped)
      pool_sources    -> train / val / 'test_new' (stratified label x source; clusters
                         shared with a held-out source are dropped)
    Every new image gets a reason in v2_decisions.csv."""
    base_dir = env.root() / "data" / "packages" / base_package
    classes = json.loads((base_dir / "classes.json").read_text(encoding="utf-8"))["classes"]
    base_rows = [{k: r[k] for k in ("uid", "label", "split", "source", "relpath")}
                 for r in _read_csv(base_dir / "splits.csv")]
    ledger = _read_csv(work / "ledger.csv.gz")
    new_src = set(heldout_sources) | set(pool_sources)
    old_clusters = {r["cluster"] for r in ledger if r["source"] not in new_src and r.get("cluster")}
    members: dict = {}
    for r in ledger:
        if r["source"] in new_src and r.get("cluster"):
            members.setdefault(r["cluster"], []).append(r)
    decisions, out = [], []
    rng = random.Random(seed)
    pool_strata: dict = {}
    for r in ledger:
        if r["source"] not in new_src:
            continue
        c = r.get("cluster")
        why = ""
        if r.get("status") != "ok" or not c:
            why = f"drop:{r.get('reason') or r.get('decision') or 'not_ok'}"
        elif r["label"] not in classes:
            why = f"drop:label_not_in_classes:{r['label']}"
        elif c in old_clusters:
            why = "drop:duplicate_of_earlier_source"
        else:
            ms = members[c]
            labs = {m["label"] for m in ms}
            srcs = {m["source"] for m in ms}
            if len(labs) > 1:
                why = "drop:label_conflict_in_cluster"
            elif r["source"] in heldout_sources and len(srcs) > 1:
                why = "drop:heldout_cluster_shared_with_other_source"
            elif r["source"] in pool_sources and srcs & set(heldout_sources):
                why = "drop:pool_cluster_shared_with_heldout"
            elif r["uid"] != min(m["uid"] for m in ms if m["source"] == r["source"]) or \
                    (r["source"] in pool_sources and r["source"] != min(srcs)):
                why = "drop:duplicate_within_new_sources"
        row = {"uid": r["uid"], "label": r["label"], "source": r["source"], "relpath": r["relpath"]}
        if not why:
            if r["source"] in heldout_sources:
                row["split"] = "ext2"
                out.append(row)
                why = "keep:ext2"
            else:
                pool_strata.setdefault((r["label"], r["source"]), []).append(row)
                why = "keep:pool"
        decisions.append({"uid": r["uid"], "source": r["source"], "label": r["label"], "relpath": r["relpath"],
                          "cluster": c, "severity": r.get("severity", ""), "decision": why})
    for key in sorted(pool_strata):
        g = sorted(pool_strata[key], key=lambda x: x["uid"])
        rng.shuffle(g)
        n = len(g)
        n_test, n_val = round(n * test_frac), round(n * val_frac)
        if n >= 3:
            n_test, n_val = max(1, n_test), max(1, n_val)
        for i, x in enumerate(g):
            x["split"] = "test_new" if i < n_test else ("val" if i < n_test + n_val else "train")
            out.append(x)
    rows = base_rows + out
    _write_csv(work / "v2_decisions.csv", decisions)
    run.write_table("v2_decisions", decisions)
    splits = ("train", "val", "test", "ext_test", "ext2", "test_new")
    table: dict = {}
    for r in rows:
        table.setdefault(r["label"], {}).setdefault(r["split"], 0)
        table[r["label"]][r["split"]] += 1
    rows_t = [{"label": l, **{s: table.get(l, {}).get(s, 0) for s in splits}} for l in classes]
    by_src: dict = {}
    for d in decisions:
        by_src.setdefault(d["source"], {}).setdefault(d["decision"], 0)
        by_src[d["source"]][d["decision"]] += 1
    run.write_table("split_counts", rows_t)
    run.save_json("v2_decisions_by_source.json", by_src)
    _write_csv(work.parent / "packages" / "_last_splits.csv", rows)
    return {"rows": rows, "classes": classes, "dropped_classes": {}, "counts": rows_t, "mode": "v2",
            "new_by_source": by_src}


def run(run, name: str = "sanabel-data", label_overrides: dict | None = None,
        drop_labels: list | None = None, min_per_class: int = 300, ext_sources: list | None = None,
        val_frac: float = 0.15, test_frac: float = 0.15, seed: int = 42, train_side: int = 512,
        upload: bool = True, split_mode: str = "clean", classes_from: str = "sanabel-data",
        work_name: str = "work", base_package: str = "sanabel-clean", heldout_sources: list | None = None,
        pool_sources: list | None = None) -> None:
    if superseded(run):
        return
    root = env.root()
    work = root / "data" / work_name
    pkg_drive = root / "data" / "packages" / name
    if split_mode == "v2":
        chooser = lambda: _choose_v2(run, work, base_package, heldout_sources or [], pool_sources or [],
                                     val_frac, test_frac, seed)
    elif split_mode == "naive":
        chooser = lambda: _choose_naive(run, work, classes_from, val_frac, test_frac, seed)
    else:
        chooser = lambda: _choose(run, work, label_overrides or {}, drop_labels or [], min_per_class,
                                  ext_sources or [], val_frac, test_frac, seed)
    sel = run.step("select_and_split", lambda: {k: v for k, v in chooser().items() if k != "rows"},
                   stall_s=10 * 60)
    rows = _read_csv(work.parent / "packages" / "_last_splits.csv")
    run.summary.update(classes=sel["classes"], dropped_classes=sel["dropped_classes"],
                       images=len(rows))
    print("   classes:", sel["classes"], "| dropped:", sel["dropped_classes"])

    def build():
        scratch = env.scratch() / "pkg" / name
        if scratch.exists():
            shutil.rmtree(scratch)
        scratch.mkdir(parents=True)
        want = {r["uid"] for r in rows}
        from PIL import Image
        zpath = scratch / "images.zip"
        done = 0
        with zipfile.ZipFile(zpath, "w", zipfile.ZIP_STORED) as zout:
            for cname in _manifest(work):
                with zipfile.ZipFile(_store(work) / "std" / f"std_{cname}.zip") as zin:
                    for nm in zin.namelist():
                        uid = nm[:-4]
                        if uid not in want:
                            continue
                        im = Image.open(io.BytesIO(zin.read(nm))).convert("RGB")
                        w, h = im.size
                        s = train_side / max(w, h)
                        if s < 1:
                            im = im.resize((round(w * s), round(h * s)), Image.LANCZOS)
                        buf = io.BytesIO()
                        im.save(buf, "JPEG", quality=92)
                        zout.writestr(nm, buf.getvalue())
                        done += 1
                        run.progress(done, len(want))
        _write_csv(scratch / "splits.csv", rows)
        counts = {c: sum(1 for r in rows if r["label"] == c) for c in sel["classes"]}
        (scratch / "classes.json").write_text(json.dumps({"classes": sel["classes"], "counts": counts},
                                                         indent=1), encoding="utf-8")
        manifest = {"name": name, "images": done, "missing": len(want) - done, "train_side": train_side,
                    "params": {"split_mode": split_mode, "min_per_class": min_per_class, "ext_sources": ext_sources,
                               "val_frac": val_frac, "test_frac": test_frac, "seed": seed},
                    "split_counts": sel["counts"], "images_zip_sha256": _sha256(zpath, run),
                    "images_zip_bytes": zpath.stat().st_size, "run_id": run.id}
        (scratch / "manifest.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")
        for f in ("splits.csv", "classes.json", "manifest.json", "images.zip"):
            copy_hb(run, scratch / f, pkg_drive / f)
        run.save_json("package_manifest.json", manifest)
        return manifest

    man = run.step("build", build, stall_s=15 * 60)
    run.summary["package"] = {k: man[k] for k in ("images", "missing", "images_zip_bytes")}
    if man["missing"]:
        run.warn(f"{man['missing']} selected images not found in std zips")

    if upload:
        def up():
            scratch = env.scratch() / "pkg" / name
            if not (scratch / "images.zip").exists():          # new session: restore from Drive
                scratch.mkdir(parents=True, exist_ok=True)
                for f in ("splits.csv", "classes.json", "manifest.json", "images.zip"):
                    copy_hb(run, pkg_drive / f, scratch / f)
            ref = kaggle_bridge.upload_dataset(run, scratch, slug=name, title=name,
                                               message=f"package {run.id}")
            return {"ref": ref}
        ref = run.step("upload_kaggle", up, stall_s=30 * 60)["ref"]
        st = run.step("kaggle_ready", lambda: kaggle_bridge.wait_dataset_ready(run, ref), stall_s=20 * 60)
        run.summary["kaggle_dataset"] = {"ref": ref, **st}
        (root / "data" / "packages" / f"{name}.kaggle.json").write_text(
            json.dumps({"ref": ref, "run_id": run.id, **st}, indent=1), encoding="utf-8")
        print(f"   ✅ Kaggle dataset ready: {ref}")
