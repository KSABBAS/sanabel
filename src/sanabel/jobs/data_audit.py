"""data_audit: fetch every source, standardize, fingerprint, deduplicate, audit.

Phase 1 of the data pipeline (docs/04). It does NOT split yet: Claude reviews the
audit (labels, overlaps, conflicts) and then queues the split/package job.

Persistent layout (Drive, survives crashes; every step resumes):
    data/raw/<SRC>/            downloaded zips + _ok.json (sha256, bytes)
    data/work/inventory.csv    one row per image file found
    data/work/chunks/meta_XXXXX.csv   per-image metadata (hashes, stats, status)
    data/work/std/std_XXXXX.zip       standardized JPEGs (long side <= max_side)
    data/work/dedup/           clusters, pairs, overlap matrix, distance histogram
    data/work/ledger.csv.gz    the full per-image ledger (every decision + reason)
    data/work/report/          data_report.md + figures (latest)
Every run also copies its tables/figures into runs/<run_id>/.
"""
from __future__ import annotations

import csv
import gzip
import hashlib
import io
import json
import multiprocessing
import os
import re
import shutil
import time
import zipfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from .. import env, kaggle_bridge
from ..recorder import DeadmanTripped

IMG_EXT = {".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff", ".webp", ".jfif"}

DEFAULT_SOURCES = [
    {"id": "S0", "kind": "kernel", "fetch_v": 2, "ref": "kareem0111985/preparing-graduation-project-data",
     "role": "train", "note": "team's cleaned 3-class data (7,766 unique per project description)"},
    {"id": "S1", "kind": "dataset", "ref": "kushagra3204/wheat-plant-diseases", "role": "train"},
    {"id": "S2", "kind": "dataset", "ref": "freedomfighter1290/wheat-disease", "role": "train"},
    {"id": "S3", "kind": "dataset", "ref": "buffyhridoy/wheat-disease", "role": "overlap_check"},
    {"id": "S4", "kind": "dataset", "ref": "shadabhussain/cgiar-computer-vision-for-crop-disease",
     "role": "ext_candidate"},
    {"id": "S5", "kind": "dataset", "ref": "olyadgetch/wheat-leaf-dataset", "role": "ext_candidate"},
    {"id": "S6", "kind": "dataset", "ref": "yasserhessein/wheat-disease-dataset-small", "role": "candidate"},
    {"id": "S8", "kind": "dataset", "ref": "jocelyndumlao/wheat-nitrogen-deficiency-and-leaf-rust-image",
     "role": "confuser"},
    {"id": "S10", "kind": "dataset", "ref": "sabaunnisa/wheat-rust-disease", "role": "candidate"},
]

# audit v2 (D-036): independent sources found by a literature/data search on 2026-12-22.
# include/exclude = regexes on the path inside the source; label_map = folder name -> label (checked first).
NEW_SOURCES_V2 = [
    {"id": "S11", "kind": "dataset", "ref": "sunfuxianghtu/wheatfungidiseases", "role": "ext_candidate",
     "licence": "CC BY 4.0", "note": "WFD2020 (Genaev et al. 2021, Russia), class folders",
     "exclude": [r"(^|/)seedlings/"]},
    {"id": "S12", "kind": "dataset", "ref": "tolgahayit/yellowrust19-yellow-rust-disease-in-wheat",
     "role": "ext_candidate", "licence": "unknown (cite Hayit et al. 2021)",
     "note": "YELLOW-RUST-19, field, Turkey; RAW only (YELLOW-RUST-19/ folder is augmented)",
     "include": [r"^RAW/"], "label_map": {"0": "healthy", "R": "yellow_rust", "MR": "yellow_rust",
                                          "MRMS": "yellow_rust", "MS": "yellow_rust", "S": "yellow_rust"},
     "severity_map": {"0": "0", "R": "R", "MR": "MR", "MRMS": "MRMS", "MS": "MS", "S": "S"}},
    {"id": "S13", "kind": "dataset", "ref": "yasaminborhani/wheatrustclassificationdataset", "role": "candidate",
     "licence": "unknown"},
    {"id": "S14", "kind": "dataset", "ref": "yilikalfikru/wheat-leaf-disease-dataset-for-dl-classification",
     "role": "candidate", "licence": "CC BY 4.0"},
    {"id": "S15", "kind": "dataset", "ref": "shamimkabirkazim/wheat-leaf-disease-dataset", "role": "candidate",
     "licence": "other"},
    {"id": "S16", "kind": "url", "role": "provenance_check", "licence": "CC BY 4.0",
     "ref": "zenodo:7573133", "note": "John Innes Centre 999-image subset (Long et al. 2023); full 19k on request",
     "stem_strip_digits": True, "label_map": {"BrownRust": "leaf_rust", "YellowRust": "yellow_rust",
                                              "Mildew": "powdery_mildew", "Septoria": "septoria", "Healthy": "healthy"},
     "url": "https://zenodo.org/api/records/7573133/files/Long%202023%20Plant%20Path%20999%20photos.zip/content"},
    {"id": "S17", "kind": "url", "role": "candidate", "licence": "GPL-3.0", "ref": "github:houzhs/wdid",
     "url": "https://github.com/houzhs/wdid/raw/HEAD/wdid.v1.zip", "exclude": [r"__MACOSX"],
     "label_map": {"PoweryMildew": "powdery_mildew", "Rust": "unmapped", "Scab": "fusarium_head_blight"}},
    {"id": "S18", "kind": "url", "role": "candidate", "licence": "none stated", "ref": "github:YcZhangSing/Dataset-of-DAE-Mask",
     "url": "https://codeload.github.com/YcZhangSing/Dataset-of-DAE-Mask/zip/HEAD", "include": [r"/img/"]},
    {"id": "S19", "kind": "url", "role": "ext_candidate", "licence": "CC BY 4.0", "ref": "mendeley:5gc7hwydwg",
     "note": "Bangladesh field images; originals only",
     "url": "https://data.mendeley.com/public-files/datasets/5gc7hwydwg/files/5c163bc0-311f-4b10-bd09-d5cb949237cc/file_downloaded",
     "include": [r"^Wheat Disease/Original Dataset/"],
     "label_map": {"FusariumFootRot": "unmapped", "BlackPoint": "unmapped", "LeafBlight": "unmapped",
                   "HealthyLeaf": "healthy", "WheatBlast": "blast"}},
]

# path phrase -> unified label (checked on normalized path components, deepest first)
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
SPLIT_TOKENS = {"train": "train", "training": "train", "val": "val", "valid": "val",
                "validation": "val", "test": "test", "testing": "test"}


# ====================================================================== helpers
def _norm(s: str) -> str:
    s = re.sub(r"[_\-.]+", " ", s.lower())
    return re.sub(r"\s+", " ", s).strip()


def map_label(parts: list[str], overrides: dict | None = None) -> tuple[str, str]:
    """Return (unified_label, matched_component). Deepest folder first, then filename.
    A source's own overrides (exact folder name -> label) win over the shared rules."""
    if overrides:
        ov = {_norm(k): v for k, v in overrides.items()}
        for comp in parts:
            if _norm(comp) in ov:
                return ov[_norm(comp)], comp
    for comp in parts:
        n = _norm(comp)
        for label, phrases in LABEL_RULES:
            for ph in phrases:
                if re.search(rf"(^|\s){re.escape(ph)}(\s|$)", n) or n.replace(" ", "") == ph.replace(" ", ""):
                    return label, comp
    return "unmapped", parts[0] if parts else ""


def _sha256(path: Path, run=None) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            b = f.read(8 << 20)
            if not b:
                break
            h.update(b)
            if run:
                run.touch()
    return h.hexdigest()


def copy_hb(run, src: Path, dst: Path) -> None:
    """Chunked copy that reports activity (Drive writes can be slow)."""
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = dst.with_suffix(dst.suffix + ".part")
    total, done, last = src.stat().st_size, 0, time.time()
    with open(src, "rb") as fi, open(tmp, "wb") as fo:
        while True:
            b = fi.read(16 << 20)
            if not b:
                break
            fo.write(b)
            done += len(b)
            run.touch()
            run.check()
            if time.time() - last >= 60:
                last = time.time()
                print(f"   … بنسخ {dst.name} للدرايف · {done / 1e6:,.0f}/{total / 1e6:,.0f} MB", flush=True)
    os.replace(tmp, dst)


def _write_csv(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    keys = list(dict.fromkeys(k for r in rows for k in r)) if rows else ["empty"]
    tmp = path.with_suffix(path.suffix + ".tmp")
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(tmp, "wt", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=keys)
        w.writeheader()
        w.writerows(rows)
    os.replace(tmp, path)


def _read_csv(path: Path) -> list[dict]:
    opener = gzip.open if path.suffix == ".gz" else open
    with opener(path, "rt", newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


# ====================================================================== image worker (top level: picklable)
def process_one(args):
    key, path, max_side = args
    r = {"key": key, "status": "ok", "reason": ""}
    try:
        import numpy as np
        from PIL import Image, ImageOps
        raw = Path(path).read_bytes()
        r["file_bytes"] = len(raw)
        r["file_sha1"] = hashlib.sha1(raw).hexdigest()
        im = Image.open(io.BytesIO(raw))
        r["format"], r["mode_in"] = im.format, im.mode
        if im.format == "JPEG" and im.size[0] * im.size[1] > 16_000_000:
            # very large field photos (WFD2020 up to 24 MP): decode at reduced scale to keep RAM low
            # on the 12 GB Colab worker; dHash / standardized copy are computed after a resize anyway
            im.draft("RGB", (4 * max_side, 4 * max_side))
            r["draft_decode"] = 1
        im = ImageOps.exif_transpose(im)
        if im.mode != "RGB":
            im = im.convert("RGB")
        w, h = im.size
        r["width"], r["height"] = w, h
        r["pixel_sha1"] = hashlib.sha1(im.tobytes()).hexdigest()
        if min(w, h) < 64:
            r["status"], r["reason"] = "rejected", "too_small"
            return r, None
        small = np.asarray(im.resize((256, 256)), dtype=np.float32)
        R, G, B = small[..., 0], small[..., 1], small[..., 2]
        r["brightness"] = round(float(small.mean()), 2)
        r["contrast"] = round(float(small.std()), 2)
        r["green_frac"] = round(float(((2 * G - R - B) > 20).mean()), 4)
        g = np.asarray(im.convert("L").resize((256, 256)), dtype=np.float32)
        lap = g[:-2, 1:-1] + g[2:, 1:-1] + g[1:-1, :-2] + g[1:-1, 2:] - 4 * g[1:-1, 1:-1]
        r["blur_var"] = round(float(lap.var()), 2)
        d = np.asarray(im.convert("L").resize((9, 8), Image.LANCZOS), dtype=np.int16)
        bits = (d[:, 1:] > d[:, :-1]).flatten()
        r["dhash"] = f"{int(''.join('1' if b else '0' for b in bits), 2):016x}"
        scale = max_side / max(w, h)
        if scale < 1:
            im = im.resize((round(w * scale), round(h * scale)), Image.LANCZOS)
        r["std_w"], r["std_h"] = im.size
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=95)
        return r, buf.getvalue()
    except Exception as e:
        r["status"], r["reason"] = "rejected", f"unreadable:{type(e).__name__}"
        return r, None


def download_url(run, url: str, dest: Path, tries: int = 4) -> None:
    """Streamed HTTP download with heartbeat and retries (Zenodo / Mendeley / GitHub archives)."""
    import urllib.request
    for k in range(1, tries + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "sanabel-audit/1.0 (academic)"})
            tmp = dest.with_suffix(dest.suffix + ".part")
            done, last = 0, time.time()
            with urllib.request.urlopen(req, timeout=120) as r, open(tmp, "wb") as f:
                total = int(r.headers.get("Content-Length") or 0)
                while True:
                    b = r.read(8 << 20)
                    if not b:
                        break
                    f.write(b)
                    done += len(b)
                    run.touch()
                    run.check()
                    if time.time() - last >= 60:
                        last = time.time()
                        print(f"   ↓ {dest.name} · {done / 1e6:,.0f}" + (f"/{total / 1e6:,.0f}" if total else "") + " MB",
                              flush=True)
            if total and done != total:
                raise IOError(f"short download {done} of {total} bytes")
            if not zipfile.is_zipfile(tmp):
                raise IOError("downloaded file is not a zip archive")
            os.replace(tmp, dest)
            return
        except DeadmanTripped:
            raise
        except Exception as e:
            run.warn(f"download attempt {k}/{tries} failed: {url}", error=str(e)[:300])
            if k == tries:
                raise
            time.sleep(30 * k)


# ====================================================================== steps
def fetch(run, s: dict, raw_root: Path) -> dict:
    dest = raw_root / s["id"]
    ok_file = dest / "_ok.json"
    if ok_file.exists():
        info = json.loads(ok_file.read_text(encoding="utf-8"))
        if info.get("fetch_v", 1) == s.get("fetch_v", 1):
            return info
        run.note(f"re-fetching {s['id']} (fetch_v {info.get('fetch_v', 1)} -> {s.get('fetch_v', 1)})")
        for z in dest.glob("*.zip"):
            z.unlink()
        ok_file.unlink()
    tmp = env.scratch() / "dl" / s["id"]
    if tmp.exists():
        shutil.rmtree(tmp)
    tmp.mkdir(parents=True)
    if s["kind"] == "dataset":
        zips = kaggle_bridge.download_dataset(run, s["ref"], tmp)
    elif s["kind"] == "url":
        z = tmp / f"{s['id']}.zip"
        download_url(run, s["url"], z)
        zips = [z]
    else:
        files = kaggle_bridge.download_kernel_output(run, s["ref"], tmp / "out")
        z = tmp / f"{s['id']}_kernel_output.zip"
        with zipfile.ZipFile(z, "w", zipfile.ZIP_STORED) as zf:
            for i, f in enumerate(sorted(files)):
                zf.write(f, f.relative_to(tmp / "out"))
                if i % 200 == 0:
                    run.touch()
        zips = [z]
    info = {"id": s["id"], "ref": s["ref"], "kind": s["kind"], "zips": [], "fetch_v": s.get("fetch_v", 1)}
    if s["kind"] == "kernel":
        info["kernel_files"] = len(files)
    if s["kind"] == "url":
        info["url"] = s["url"]
    local = str(dest).startswith(str(env.scratch()))       # v2 raw stays on the worker disk: move, not copy
    for z in zips:
        if local:
            dest.mkdir(parents=True, exist_ok=True)
            shutil.move(str(z), str(dest / z.name))
        else:
            copy_hb(run, z, dest / z.name)
        zf_ = dest / z.name
        info["zips"].append({"name": z.name, "bytes": zf_.stat().st_size, "sha256": _sha256(zf_, run)})
    info["bytes"] = sum(z["bytes"] for z in info["zips"])
    ok_file.write_text(json.dumps(info, indent=1), encoding="utf-8")
    shutil.rmtree(tmp, ignore_errors=True)
    return info


def extract(run, sid: str, raw_root: Path, out_root: Path) -> Path:
    out = out_root / sid
    marker = out / "_extracted"
    sig = json.dumps(sorted((p.name, p.stat().st_size) for p in (raw_root / sid).glob("*.zip")))
    # old markers say "ok" (no signature): trust them, except S0 whose raw zip changed (fetch_v 2)
    if marker.exists() and (marker.read_text() == sig or (marker.read_text() == "ok" and sid != "S0")):
        return out
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    queue = [(p, out) for p in sorted((raw_root / sid).glob("*.zip"))]
    depth = 0
    while queue and depth < 3:
        nxt = []
        for z, where in queue:
            with zipfile.ZipFile(z) as zf:
                for i, m in enumerate(zf.infolist()):
                    zf.extract(m, where)
                    if i % 200 == 0:
                        run.touch()
                        run.check()
            for inner in sorted(where.rglob("*.zip")):
                if inner != z:
                    target = inner.with_suffix("")
                    target.mkdir(exist_ok=True)
                    nxt.append((inner, target))
        queue, depth = nxt, depth + 1
    marker.write_text(sig)
    return out


def _reusable(sources: list[dict], reuse_from: Path | None) -> dict:
    """Inventory rows of an earlier audit, per source (only sources without filters/overrides changes)."""
    if not reuse_from or not (reuse_from / "inventory.csv").exists():
        return {}
    keep = {s["id"] for s in sources if s["id"] in {x["id"] for x in DEFAULT_SOURCES}}
    old: dict = {}
    for r in _read_csv(reuse_from / "inventory.csv"):
        if r["source"] in keep:
            old.setdefault(r["source"], []).append(r)
    return old


def inventory(run, sources: list[dict], ext_root: Path, work: Path, reuse_from: Path | None = None) -> dict:
    rows, other = [], []
    old = _reusable(sources, reuse_from)
    for s in sources:
        if s["id"] in old:                              # v1 source: same files, same chunks
            rows.extend(old[s["id"]])
            continue
        base = ext_root / s["id"]
        if not base.exists():
            continue
        for p in sorted(base.rglob("*")):
            if not p.is_file() or p.name.startswith("_"):
                continue
            rel = p.relative_to(base).as_posix()
            if s.get("include") and not any(re.search(x, rel, re.I) for x in s["include"]):
                continue
            if s.get("exclude") and any(re.search(x, rel, re.I) for x in s["exclude"]):
                continue
            if p.suffix.lower() not in IMG_EXT:
                if p.suffix.lower() != ".zip":
                    other.append({"source": s["id"], "relpath": rel, "bytes": p.stat().st_size})
                continue
            stem = re.sub(r"[\d_ ()-]+$", "", p.stem) if s.get("stem_strip_digits") else p.stem
            parts = list(reversed(p.parent.relative_to(base).parts)) + [stem]
            label, matched = map_label(parts, s.get("label_map"))
            sev = next((s["severity_map"][c] for c in reversed(p.relative_to(base).parts[:-1])
                        if c in s.get("severity_map", {})), "")
            toks = {_norm(x) for x in p.relative_to(base).parts[:-1]}
            split = next((SPLIT_TOKENS[t] for t in toks if t in SPLIT_TOKENS), "")
            flags = []
            if any("aug" in t for t in toks):
                flags.append("augmented_path")
            rows.append({"key": f"{s['id']}/{rel}", "uid": hashlib.sha1(f"{s['id']}/{rel}".encode()).hexdigest()[:16],
                         "source": s["id"], "relpath": rel, "abspath": str(p),
                         "folder_label": p.parent.name, "matched_on": matched,
                         "label": label, "split_hint": split, "flags": "|".join(flags), "severity": sev})
        run.touch()
    _write_csv(work / "inventory.csv", rows)
    _write_csv(work / "non_image_files.csv", other)
    # keep small text/CSV files from the team kernel for inspection
    for o in other:
        if o["source"] == "S0" and o["bytes"] < 5_000_000:
            src = ext_root / "S0" / o["relpath"]
            dst = run.path(f"artifacts/S0_files/{o['relpath']}")
            shutil.copy2(src, dst)
    counts: dict = {}
    for r in rows:
        counts.setdefault(r["source"], {}).setdefault(r["label"], 0)
        counts[r["source"]][r["label"]] += 1
    return {"images": len(rows), "non_image_files": len(other), "by_source_label": counts}


def _chunk_plan(inv: list[dict], chunk_size: int, max_side: int) -> list[tuple[str, list[dict]]]:
    """Chunks per source; the name carries a hash of the chunk's keys + settings, so a
    chunk is only reused when it holds exactly the same images (adding a source later
    never mis-maps old chunk files)."""
    by_src: dict = {}
    for r in inv:
        by_src.setdefault(r["source"], []).append(r)
    plan = []
    for src in sorted(by_src):
        rows = by_src[src]
        for i in range(0, len(rows), chunk_size):
            chunk = rows[i:i + chunk_size]
            h = hashlib.sha1(("|".join(r["key"] for r in chunk) + f"#{max_side}").encode()).hexdigest()[:10]
            plan.append((f"{src}_{i // chunk_size:04d}_{h}", chunk))
    return plan


def _store(work: Path) -> Path:
    """Folder that holds chunks/ and std/. Audit versions share it (chunk names hash their content),
    so audit v2 never re-processes images that v1 already processed."""
    p = work / "store.txt"
    return (work / p.read_text(encoding="utf-8").strip()).resolve() if p.exists() else work


def _manifest(work: Path) -> list[str]:
    return json.loads((work / "chunks_manifest.json").read_text(encoding="utf-8"))


def process(run, work: Path, chunk_size: int, max_side: int) -> dict:
    inv = _read_csv(work / "inventory.csv")
    plan = _chunk_plan(inv, chunk_size, max_side)
    chunks = [c for _, c in plan]
    store = _store(work)
    (store / "chunks").mkdir(parents=True, exist_ok=True)
    (store / "std").mkdir(parents=True, exist_ok=True)
    done_imgs, total = 0, len(inv)
    workers = max(1, (os.cpu_count() or 2))
    t0 = time.time()
    for ci, (cname, chunk) in enumerate(plan):
        meta_p = store / "chunks" / f"meta_{cname}.csv"
        zip_p = store / "std" / f"std_{cname}.zip"
        if meta_p.exists() and zip_p.exists():
            done_imgs += len(chunk)
            run.progress(done_imgs, total, chunk=ci, skipped=True)
            continue
        missing = [r["abspath"] for r in chunk if not Path(r["abspath"]).exists()]
        if missing:     # never record an image as rejected because the worker lost its disk
            raise FileNotFoundError(f"{len(missing)} of {len(chunk)} files of chunk {cname} are missing "
                                    f"(e.g. {missing[0]}); re-extract before processing")
        tmp_zip = env.scratch() / f"std_{cname}.zip"
        metas = []
        ctx = multiprocessing.get_context("fork") if "fork" in multiprocessing.get_all_start_methods() else None
        ex = ProcessPoolExecutor(max_workers=workers, mp_context=ctx)
        try:
            args = [(r["key"], r["abspath"], max_side) for r in chunk]
            with zipfile.ZipFile(tmp_zip, "w", zipfile.ZIP_STORED) as zf:
                for row, (meta, jpg) in zip(chunk, ex.map(process_one, args, chunksize=8)):
                    meta["uid"] = row["uid"]
                    if jpg is not None:
                        zf.writestr(f"{row['uid']}.jpg", jpg)
                        meta["std_bytes"] = len(jpg)
                    metas.append(meta)
                    done_imgs += 1
                    run.progress(done_imgs, total, chunk=ci, chunks=len(chunks))
        finally:
            ex.shutdown(wait=False, cancel_futures=True)
        tmp_meta = env.scratch() / meta_p.name
        _write_csv(tmp_meta, metas)
        copy_hb(run, tmp_zip, zip_p)     # zip first, meta last = chunk commit marker
        copy_hb(run, tmp_meta, meta_p)
        tmp_zip.unlink(missing_ok=True)
        rej = sum(1 for m in metas if m["status"] != "ok")
        run.metric("process_chunks", chunk=cname, images=len(chunk), rejected=rej,
                   seconds=round(time.time() - t0, 1))
    (work / "chunks_manifest.json").write_text(json.dumps([n for n, _ in plan]), encoding="utf-8")
    return {"images": total, "chunks": len(chunks), "workers": workers}


def _popcount64(x):
    import numpy as np
    if hasattr(np, "bitwise_count"):
        return np.bitwise_count(x)
    lut = np.array([bin(i).count("1") for i in range(256)], dtype=np.uint8)
    return lut[x.view(np.uint8)].reshape(*x.shape, 8).sum(-1)


def dedup(run, work: Path, threshold: int) -> dict:
    import numpy as np
    inv = {r["key"]: r for r in _read_csv(work / "inventory.csv")}
    metas = []
    for cname in _manifest(work):
        metas.extend(_read_csv(_store(work) / "chunks" / f"meta_{cname}.csv"))
    ok = [m for m in metas if m.get("status") == "ok" and m.get("dhash")]
    n = len(ok)
    parent = list(range(n))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[max(ra, rb)] = min(ra, rb)

    # exact duplicates
    first: dict = {}
    exact_pairs = 0
    for i, m in enumerate(ok):
        k = m["pixel_sha1"]
        if k in first:
            union(first[k], i)
            exact_pairs += 1
        else:
            first[k] = i
    # near duplicates
    h = np.array([int(m["dhash"], 16) for m in ok], dtype=np.uint64)
    hist = np.zeros(65, dtype=np.int64)
    pairs = []
    B = 256
    for s in range(0, n, B):
        d = _popcount64(h[s:s + B, None] ^ h[None, :]).astype(np.int16)
        for r in range(d.shape[0]):
            d[r, : s + r + 1] = 99          # only j > i
        mins = d.min(axis=1)
        mins = mins[mins < 99]
        hist += np.bincount(np.clip(mins, 0, 64), minlength=65)[:65]
        ii, jj = np.nonzero(d <= threshold)
        for a, b in zip(ii + s, jj):
            union(int(a), int(b))
            pairs.append((int(a), int(b), int(d[a - s, b])))
        run.progress(min(s + B, n), n)
    # clusters
    roots = [find(i) for i in range(n)]
    size: dict = {}
    for r in roots:
        size[r] = size.get(r, 0) + 1
    clusters: dict = {}
    for i, r in enumerate(roots):
        clusters.setdefault(r, []).append(i)
    conflicts = []
    cluster_label = {}
    for r, members in clusters.items():
        labels = {inv[ok[i]["key"]]["label"] for i in members} - {"unmapped"}
        cluster_label[r] = labels.pop() if len(labels) == 1 else ("conflict" if labels else "unmapped")
        if cluster_label[r] == "conflict":
            conflicts.append({"cluster": f"C{r}", "size": len(members),
                              "labels": "|".join(sorted({inv[ok[i]['key']]['label'] for i in members})),
                              "keys": "|".join(ok[i]["key"] for i in members[:20])})
    # source overlap (clusters shared by sources)
    srcs = sorted({inv[m["key"]]["source"] for m in ok})
    overlap = {a: {b: 0 for b in srcs} for a in srcs}
    for members in clusters.values():
        ss = {inv[ok[i]["key"]]["source"] for i in members}
        for a in ss:
            for b in ss:
                overlap[a][b] += 1
    dd = work / "dedup"
    _write_csv(dd / "pairs.csv", [{
        "key_a": ok[a]["key"], "key_b": ok[b]["key"], "distance": dist,
        "source_a": inv[ok[a]["key"]]["source"], "source_b": inv[ok[b]["key"]]["source"],
        "label_a": inv[ok[a]["key"]]["label"], "label_b": inv[ok[b]["key"]]["label"]}
        for a, b, dist in pairs])
    _write_csv(dd / "conflicts.csv", conflicts)
    _write_csv(dd / "source_overlap.csv", [{"source": a, **overlap[a]} for a in srcs])
    _write_csv(dd / "min_distance_hist.csv", [{"distance": i, "images": int(c)} for i, c in enumerate(hist)])
    # ledger: one row per image file, every decision
    meta_by_key = {m["key"]: m for m in metas}
    idx = {m["key"]: i for i, m in enumerate(ok)}
    ledger = []
    for key, row in inv.items():
        m = meta_by_key.get(key, {})
        rec = {k: v for k, v in row.items() if k != "abspath"}
        rec.update({k: m.get(k, "") for k in ("status", "reason", "format", "mode_in", "width", "height",
                                              "file_bytes", "brightness", "contrast", "green_frac",
                                              "blur_var", "dhash", "pixel_sha1", "file_sha1")})
        if key in idx:
            r = roots[idx[key]]
            rep = ok[clusters[r][0]]["key"]
            rec.update(cluster=f"C{r}", cluster_size=size[r], cluster_label=cluster_label[r],
                       representative=(rep == key), dup_of="" if rep == key else rep)
            if cluster_label[r] == "conflict":
                rec["decision"] = "drop:label_conflict"
            elif rep != key:
                rec["decision"] = "drop:duplicate"
            elif row["label"] == "unmapped":
                rec["decision"] = "hold:unmapped_label"
            else:
                rec["decision"] = "keep"
        else:
            rec["decision"] = f"drop:{m.get('reason') or 'not_processed'}"
        ledger.append(rec)
    _write_csv(work / "ledger.csv.gz", ledger)
    run.write_table("ledger", ledger)
    run.write_table("dedup_conflicts", conflicts)
    return {"ok_images": n, "exact_dup_pairs": exact_pairs, "near_pairs": len(pairs),
            "clusters": len(clusters), "conflict_clusters": len(conflicts), "threshold": threshold}


def report(run, work: Path, sources: list[dict], fetch_status: dict) -> dict:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from PIL import Image

    ledger = _read_csv(work / "ledger.csv.gz")
    rep_dir = work / "report"
    rep_dir.mkdir(parents=True, exist_ok=True)

    # counts
    keep = [r for r in ledger if r["decision"] == "keep"]
    labels = sorted({r["label"] for r in ledger})
    srcs = sorted({r["source"] for r in ledger})
    table = {(s, l): {"files": 0, "keep": 0} for s in srcs for l in labels}
    for r in ledger:
        table[(r["source"], r["label"])]["files"] += 1
        if r["decision"] == "keep":
            table[(r["source"], r["label"])]["keep"] += 1
    counts_rows = [{"source": s, "label": l, **table[(s, l)]} for s in srcs for l in labels
                   if table[(s, l)]["files"]]
    run.write_table("class_counts", counts_rows)
    decisions: dict = {}
    for r in ledger:
        decisions[r["decision"]] = decisions.get(r["decision"], 0) + 1
    unmapped: dict = {}
    for r in ledger:
        if r["label"] == "unmapped":
            k = (r["source"], r["folder_label"])
            unmapped[k] = unmapped.get(k, 0) + 1
    unmapped_rows = [{"source": s, "folder_label": f, "files": c}
                     for (s, f), c in sorted(unmapped.items(), key=lambda x: -x[1])]
    run.write_table("unmapped_labels", unmapped_rows)

    # figure: unique (kept) images per label, stacked by source
    fig, ax = plt.subplots(figsize=(10, 5))
    bottom = [0] * len(labels)
    for s in srcs:
        vals = [table[(s, l)]["keep"] for l in labels]
        ax.bar(labels, vals, bottom=bottom, label=s)
        bottom = [a + b for a, b in zip(bottom, vals)]
    ax.set_title("Unique images kept per label (stacked by source)")
    ax.tick_params(axis="x", rotation=45)
    ax.legend(fontsize=7, ncol=2)
    run.save_fig(fig, "kept_per_label")
    fig.savefig(rep_dir / "kept_per_label.png", dpi=140, bbox_inches="tight")
    plt.close(fig)

    # figure: dHash min-distance histogram
    hist = _read_csv(work / "dedup" / "min_distance_hist.csv")
    fig, ax = plt.subplots(figsize=(8, 3.5))
    ax.bar([int(h["distance"]) for h in hist][:21], [int(h["images"]) for h in hist][:21])
    ax.set_title("Nearest-neighbour dHash distance per image (0 = identical)")
    run.save_fig(fig, "dhash_min_distance")
    plt.close(fig)

    # figure: source overlap
    ov = _read_csv(work / "dedup" / "source_overlap.csv")
    if ov:
        names = [o["source"] for o in ov]
        import numpy as np
        mat = np.array([[int(o[n]) for n in names] for o in ov], dtype=float)
        frac = mat / np.maximum(np.diag(mat)[:, None], 1)
        fig, ax = plt.subplots(figsize=(6, 5))
        im = ax.imshow(frac, vmin=0, vmax=1, cmap="viridis")
        ax.set_xticks(range(len(names)), names, rotation=45)
        ax.set_yticks(range(len(names)), names)
        for i in range(len(names)):
            for j in range(len(names)):
                ax.text(j, i, f"{frac[i, j]:.0%}", ha="center", va="center", fontsize=7, color="w")
        ax.set_title("Share of row-source clusters also found in column source")
        fig.colorbar(im)
        run.save_fig(fig, "source_overlap")
        plt.close(fig)

    # sample grids per (source, label) from standardized images
    metas_chunk = {}
    for ci in _manifest(work):
        for m in _read_csv(_store(work) / "chunks" / f"meta_{ci}.csv"):
            metas_chunk[m["uid"]] = ci
    groups: dict = {}
    for r in keep:
        groups.setdefault((r["source"], r["label"]), []).append(r["uid"])
    zcache: dict = {}
    for gi, ((s, l), uids) in enumerate(sorted(groups.items())):
        pick = uids[:: max(1, len(uids) // 36)][:36]
        fig, axes = plt.subplots(6, 6, figsize=(9, 9))
        for ax, uid in zip(axes.flat, pick + [None] * (36 - len(pick))):
            ax.axis("off")
            if uid is None:
                continue
            ci = metas_chunk.get(uid)
            if ci is None:
                continue
            if ci not in zcache:
                zcache[ci] = zipfile.ZipFile(_store(work) / "std" / f"std_{ci}.zip")
            try:
                img = Image.open(io.BytesIO(zcache[ci].read(f"{uid}.jpg")))
                img.thumbnail((160, 160))
                ax.imshow(img)
            except KeyError:
                pass
        fig.suptitle(f"{s} · {l} · {len(uids)} kept")
        run.save_fig(fig, f"grid_{s}_{l}", dpi=110)
        plt.close(fig)
        run.progress(gi + 1, len(groups))
    for z in zcache.values():
        z.close()

    # markdown report
    ov_rows = _read_csv(work / "dedup" / "source_overlap.csv")
    lines = ["# Data audit report", "", f"Run: `{run.id}`", "",
             "## Sources", "", "| id | ref | role | fetch | images |", "|---|---|---|---|---|"]
    img_by_src = {s: sum(1 for r in ledger if r["source"] == s) for s in srcs}
    for s in sources:
        lines.append(f"| {s['id']} | {s['ref']} | {s.get('role', '')} | {fetch_status.get(s['id'], '?')} | "
                     f"{img_by_src.get(s['id'], 0)} |")
    lines += ["", "## Decisions", "", "| decision | images |", "|---|---|"]
    lines += [f"| {k} | {v} |" for k, v in sorted(decisions.items(), key=lambda x: -x[1])]
    lines += ["", "## Kept (unique) per label", "", "| label | kept | sources |", "|---|---|---|"]
    for l in labels:
        k = sum(table[(s, l)]["keep"] for s in srcs)
        ss = ", ".join(f"{s}:{table[(s, l)]['keep']}" for s in srcs if table[(s, l)]["keep"])
        lines.append(f"| {l} | {k} | {ss} |")
    lines += ["", "## Unmapped folder labels (need a mapping decision)", "",
              "| source | folder | files |", "|---|---|---|"]
    lines += [f"| {u['source']} | {u['folder_label']} | {u['files']} |" for u in unmapped_rows[:60]]
    lines += ["", "## Cross-source overlap (clusters shared)", ""]
    if ov_rows:
        names = [o["source"] for o in ov_rows]
        lines += ["| | " + " | ".join(names) + " |", "|---" * (len(names) + 1) + "|"]
        lines += [f"| {o['source']} | " + " | ".join(o[n] for n in names) + " |" for o in ov_rows]
    md = "\n".join(lines)
    run.save_text("data_report.md", md)
    (rep_dir / "data_report.md").write_text(md, encoding="utf-8")
    return {"decisions": decisions, "kept_total": len(keep),
            "kept_per_label": {l: sum(table[(s, l)]["keep"] for s in srcs) for l in labels},
            "unmapped_groups": len(unmapped_rows)}


# ====================================================================== job
def _raw(s: dict, raw_root: Path) -> Path:
    return env.scratch() / "raw_v2" if s.get("raw") == "scratch" or s in NEW_SOURCES_V2 else raw_root


def run(run, sources: list | None = None, near_threshold: int = 6, chunk_size: int = 1000,
        max_side: int = 768, work_name: str = "work", add_v2_sources: bool = False,
        reuse_inventory_from: str | None = None) -> None:
    sources = list(sources or DEFAULT_SOURCES) + (NEW_SOURCES_V2 if add_v2_sources else [])
    root = env.root()
    raw_root, work = root / "data" / "raw", root / "data" / work_name
    work.mkdir(parents=True, exist_ok=True)
    if work_name != "work" and not (work / "store.txt").exists():
        (work / "store.txt").write_text("../work", encoding="utf-8")     # share v1 chunks
    reuse = root / "data" / reuse_inventory_from if reuse_inventory_from else None
    ext_root = env.scratch() / "extracted"
    run.save_json("sources.json", sources)

    fetch_status = {}
    for s in sources:
        try:
            rr = _raw(s, raw_root)
            if rr != raw_root:
                # worker-disk raw: a step checkpoint from an earlier VM proves nothing, the disk may be new.
                # fetch() itself is idempotent (_ok.json next to the zips), so always call it.
                with run.stage(f"fetch:{s['id']}", stall_s=20 * 60):
                    info = fetch(run, s, rr)
            else:
                info = run.step(f"fetch:{s['id']}", lambda s=s: fetch(run, s, rr), stall_s=20 * 60,
                                ref=s["ref"])
            fetch_status[s["id"]] = "ok"
            run.metric("sources", source=s["id"], ref=s["ref"], status="ok", bytes=info.get("bytes"))
        except DeadmanTripped:
            raise
        except Exception as e:
            fetch_status[s["id"]] = f"failed: {str(e)[:120]}"
            run.metric("sources", source=s["id"], ref=s["ref"], status="failed", error=str(e)[:500])
            run.warn(f"source {s['id']} failed, continuing without it", error=str(e)[:500])
    got = [s for s in sources if fetch_status[s["id"]] == "ok"]
    if not any(s["id"] == "S0" for s in got):
        run.warn("team data (S0) not available; audit continues with the other sources")
    run.summary["fetch"] = fetch_status

    reused = set(_reusable(got, reuse))
    if reused:
        run.note(f"reusing v1 inventory (no re-extract) for {sorted(reused)}")
    if not run.is_done("process") or any(_raw(s, raw_root) != raw_root for s in got):
        with run.stage("extract", stall_s=15 * 60):
            for s in got:
                if s["id"] in reused:
                    continue
                extract(run, s["id"], _raw(s, raw_root), ext_root)
                run.note(f"extracted {s['id']}")

    run.summary["inventory"] = run.step("inventory", lambda: inventory(run, got, ext_root, work, reuse),
                                        stall_s=15 * 60)
    run.summary["process"] = run.step("process", lambda: process(run, work, chunk_size, max_side),
                                      stall_s=15 * 60)
    run.summary["dedup"] = run.step("dedup", lambda: dedup(run, work, near_threshold), stall_s=20 * 60)
    run.summary["report"] = report(run, work, sources, fetch_status)   # always regenerate (cheap)
    run.note("audit ready: data/work/report/data_report.md")
