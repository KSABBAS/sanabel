"""Write notebooks/public/sanabel_audit_reproduction.ipynb: a self-contained Kaggle notebook that re-runs the
duplicate audit on the original public datasets and recomputes the headline numbers (66.8%, 86.8%, 77.5%).

It mirrors src/sanabel/jobs/data_audit.py (pixel SHA-1, 9x8 LANCZOS dHash, union-find at distance 0, label rules)
and analysis.py (naive 70/15/15 split, five seeds). It needs no private code, data or weights.

    python scripts/make_public_notebook.py
"""
import json
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
OUT = REPO / "notebooks/public/sanabel_audit_reproduction.ipynb"

MD = lambda s: {"cell_type": "markdown", "metadata": {}, "source": s.strip("\n").splitlines(keepends=True)}
CODE = lambda s: {"cell_type": "code", "metadata": {}, "execution_count": None, "outputs": [],
                  "source": s.strip("\n").splitlines(keepends=True)}

cells = [
    MD("""
# Sanabel: reproduce the wheat disease duplicate audit

This notebook re-runs, from the original public datasets, the audit behind our headline numbers:

| claim | value in the paper |
|---|---|
| readable images that are duplicates (identical or re-encoded copies) | **66.8%** |
| test images with a copy in training under a random 70/15/15 split | **86.8%** |
| S1's published test split contained in its own training split | **77.5%** |

Attach the nine inputs listed in the next cell (*Add Input* in the right panel), then *Run All*.
Nothing here depends on our private code, data or model: every step is in this notebook.
Runtime: about 20–30 minutes on a CPU session.
"""),
    CODE("""
# The nine sources of the first audit (S7 and S9 were dropped before the audit: unavailable / not wheat).
SOURCES = {
    "S0":  "kareem0111985/preparing-graduation-project-data",   # notebook output
    "S1":  "kushagra3204/wheat-plant-diseases",
    "S2":  "freedomfighter1290/wheat-disease",
    "S3":  "buffyhridoy/wheat-disease",
    "S4":  "shadabhussain/cgiar-computer-vision-for-crop-disease",
    "S5":  "olyadgetch/wheat-leaf-dataset",
    "S6":  "yasserhessein/wheat-disease-dataset-small",
    "S8":  "jocelyndumlao/wheat-nitrogen-deficiency-and-leaf-rust-image",
    "S10": "sabaunnisa/wheat-rust-disease",
}
import os, glob
from pathlib import Path
ROOT = Path("/kaggle/input")
def locate(ref):
    # match owner AND name: two of the sources are both called "wheat-disease"
    owner, slug = ref.split("/")
    for p in (ROOT / "datasets" / owner / slug, ROOT / "notebooks" / owner / slug, ROOT / slug):
        if p.is_dir():
            return p
    return None
roots = {s: locate(r) for s, r in SOURCES.items()}
for s, p in roots.items():
    print(f"{s:4s} {'OK ' if p else 'MISSING'} {p or SOURCES[s]}")
assert all(roots.values()), "attach the missing inputs, then re-run"
assert len(set(roots.values())) == len(roots), "two sources resolved to the same folder"
"""),
    MD("## 1. Inventory and label mapping\nFolder names are mapped to nine canonical labels with the same rules as our pipeline (deepest folder first)."),
    CODE("""
import re
IMG_EXT = {".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff", ".webp", ".jfif"}
LABEL_RULES = [
    ("yellow_rust", ["yellow rust", "yellowrust", "stripe rust", "striperust", "rust yellow", "rust stripe"]),
    ("leaf_rust", ["brown rust", "brownrust", "leaf rust", "leafrust", "rust leaf", "rust brown"]),
    ("stem_rust", ["stem rust", "stemrust", "black rust", "blackrust", "rust stem", "rust black"]),
    ("septoria", ["septoria"]),
    ("powdery_mildew", ["powdery mildew", "mildew", "powdery"]),
    ("loose_smut", ["loose smut", "smut loose", "smut"]),
    ("blast", ["blast"]),
    ("fusarium_head_blight", ["fusarium", "head blight", "scab", "fhb"]),
    ("tan_spot", ["tan spot", "tanspot"]),
    ("healthy", ["healthy", "health", "normal"]),
]
SPLIT = {"train": "train", "training": "train", "val": "val", "valid": "val", "validation": "val", "test": "test", "testing": "test"}
def norm(s): return re.sub(r"\\s+", " ", re.sub(r"[_\\-.]+", " ", s.lower())).strip()
def map_label(parts):
    for comp in parts:
        n = norm(comp)
        for label, phrases in LABEL_RULES:
            for ph in phrases:
                if re.search(rf"(^|\\s){re.escape(ph)}(\\s|$)", n) or n.replace(" ", "") == ph.replace(" ", ""):
                    return label
    return "unmapped"
rows = []
for s, root in roots.items():
    for p in root.rglob("*"):
        if p.suffix.lower() in IMG_EXT and p.is_file():
            rel = p.relative_to(root)
            dirs = list(rel.parts[:-1])
            parts = list(reversed(dirs)) + [rel.stem]
            hint = next((SPLIT[norm(d)] for d in dirs if norm(d) in SPLIT), "")
            rows.append({"source": s, "path": str(p), "rel": str(rel), "label": map_label(parts), "split_hint": hint})
import collections
print(len(rows), "image files"); print(collections.Counter(r["source"] for r in rows))
"""),
    MD("## 2. Fingerprint every image\nPixel SHA-1 of the decoded RGB image (catches re-encoded copies) and a 64-bit dHash (9×8 grey, LANCZOS)."),
    CODE("""
import hashlib, io
import numpy as np
from PIL import Image, ImageOps
from concurrent.futures import ProcessPoolExecutor
def fingerprint(path):
    try:
        im = Image.open(path)
        if im.format == "JPEG" and im.size[0] * im.size[1] > 16_000_000:
            im.draft("RGB", (3072, 3072))
        im = ImageOps.exif_transpose(im)
        if im.mode != "RGB":
            im = im.convert("RGB")
        w, h = im.size
        px = hashlib.sha1(im.tobytes()).hexdigest()
        if min(w, h) < 64:
            return {"status": "too_small"}
        d = np.asarray(im.convert("L").resize((9, 8), Image.LANCZOS), dtype=np.int16)
        bits = (d[:, 1:] > d[:, :-1]).flatten()
        return {"status": "ok", "pixel_sha1": px, "dhash": int("".join("1" if b else "0" for b in bits), 2)}
    except Exception as e:
        return {"status": "unreadable"}
with ProcessPoolExecutor(os.cpu_count()) as ex:
    fps = list(ex.map(fingerprint, [r["path"] for r in rows], chunksize=64))
for r, f in zip(rows, fps):
    r.update(f)
ok = [r for r in rows if r["status"] == "ok"]
print(f"readable: {len(ok):,}  (paper: 50,221)")
"""),
    MD("## 3. Cluster duplicates\nTwo images are linked if their decoded pixels are identical or their dHash distance is 0. Linked images form clusters (union-find)."),
    CODE("""
parent = list(range(len(ok)))
def find(a):
    while parent[a] != a:
        parent[a] = parent[parent[a]]; a = parent[a]
    return a
def union(a, b):
    ra, rb = find(a), find(b)
    if ra != rb: parent[max(ra, rb)] = min(ra, rb)
for key in ("pixel_sha1", "dhash"):
    first = {}
    for i, r in enumerate(ok):
        k = r[key]
        if k in first: union(first[k], i)
        else: first[k] = i
for i, r in enumerate(ok):
    r["cluster"] = find(i)
unique = len({r["cluster"] for r in ok})
print(f"unique clusters: {unique:,}  (paper: 16,682)")
print(f"duplicates: {100 * (1 - unique / len(ok)):.1f}%  (paper: 66.8%)")
"""),
    MD("## 4. Leakage\n**Random split:** pool every labelled image, split 70/15/15 at random (five seeds), count test images whose cluster also appears in training. **Published split:** S1's own train/test folders."),
    CODE("""
import random
mapped = [r for r in ok if r["label"] != "unmapped"]
sims = []
for sd in range(5):
    idx = list(range(len(mapped))); random.Random(sd).shuffle(idx)
    n = len(idx); test = idx[: int(0.15 * n)]; train = idx[int(0.30 * n):]
    tr = {mapped[i]["cluster"] for i in train}
    sims.append(100 * sum(mapped[i]["cluster"] in tr for i in test) / len(test))
print(f"random-split leakage: {np.mean(sims):.1f}% (sd {np.std(sims, ddof=1):.2f})  (paper: 86.8%)")
s1 = [r for r in ok if r["source"] == "S1"]
tr = {r["cluster"] for r in s1 if r["split_hint"] == "train"}
te = [r for r in s1 if r["split_hint"] == "test"]
print(f"S1 published test inside its own train: {100 * sum(r['cluster'] in tr for r in te) / len(te):.1f}%  (paper: 77.5%)")
"""),
    MD("## 5. Overlap between sources\nShare of each source's images that have a copy in another source."),
    CODE("""
by_cluster = collections.defaultdict(set)
for r in ok: by_cluster[r["cluster"]].add(r["source"])
for s in SOURCES:
    rs = [r for r in ok if r["source"] == s]
    cross = sum(len(by_cluster[r["cluster"]]) > 1 for r in rs)
    print(f"{s:4s} {len(rs):6,} images   {100 * cross / max(1, len(rs)):5.1f}% shared with another source")
"""),
    MD("## 6. Look at the copies yourself\nRandom clusters that span more than one source. Each row is one cluster."),
    CODE("""
import matplotlib.pyplot as plt
multi = [c for c, ss in by_cluster.items() if len(ss) > 1]
members = collections.defaultdict(list)
for r in ok: members[r["cluster"]].append(r)
rng = random.Random(0)
show = rng.sample(multi, 6)
fig, axes = plt.subplots(6, 4, figsize=(12, 18))
for row, c in zip(axes, show):
    ms = sorted(members[c], key=lambda r: r["source"])[:4]
    for ax in row: ax.axis("off")
    for ax, r in zip(row, ms):
        ax.imshow(Image.open(r["path"]).convert("RGB")); ax.set_title(f"{r['source']} · {r['label']}", fontsize=9)
plt.tight_layout(); plt.show()
"""),
    MD("""
## What this shows

Most public wheat disease images are copies of each other. When they are pooled and split at random, the test set is
mostly made of images whose copies are in the training set, so the reported accuracy measures memory, not diagnosis.
In the paper, the same model scores 0.939 on such a split and 0.734 on a source it has never seen; on a split that
keeps duplicate clusters together, the gap shrinks to 4.9 points.

Small differences from the paper's figures can come from dataset versions updated after 2026-12-22.
"""),
]

nb = {"cells": cells, "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
                                   "language_info": {"name": "python"}}, "nbformat": 4, "nbformat_minor": 5}
OUT.parent.mkdir(parents=True, exist_ok=True)
OUT.write_text(json.dumps(nb, indent=1), encoding="utf-8")
(REPO / "site/downloads/Sanabel_Audit_Notebook.ipynb").write_text(json.dumps(nb, indent=1), encoding="utf-8")
print(f"wrote {OUT.relative_to(REPO)} ({len(cells)} cells)")
