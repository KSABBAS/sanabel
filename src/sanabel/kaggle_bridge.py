"""Drive Kaggle from Colab through the official Kaggle CLI.

- download public/own datasets and kernel outputs (with heartbeat + timeouts),
- push a private script kernel (GPU + internet), wait for it, pull its outputs,
- create / version private Kaggle datasets (ship data + weights; no secrets on Kaggle).

Credentials: KAGGLE_USERNAME + KAGGLE_KEY (or KAGGLE_API_TOKEN), exported to env
by the launcher from Colab Secrets or Sanabel/secrets/kaggle.json.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import time
from pathlib import Path

from . import env

FINAL = ("complete", "error", "cancel")


def ensure_cli() -> None:
    if shutil.which("kaggle") is None:
        env.pip_install("kaggle")


def username() -> str:
    u = env.secret("KAGGLE_USERNAME")
    if not u:
        raise RuntimeError("KAGGLE_USERNAME is missing (Colab Secrets or Sanabel/secrets/kaggle.json)")
    return u


def cli(*args: str, timeout: int = 300) -> tuple[int, str]:
    """Short CLI calls (status, list). Long transfers go through run.exec."""
    ensure_cli()
    try:
        p = subprocess.run(["kaggle", *args], capture_output=True, text=True, timeout=timeout)
        return p.returncode, (p.stdout + p.stderr).strip()
    except subprocess.TimeoutExpired:
        return -9, f"timeout after {timeout}s"


def _slugify(s: str) -> str:
    return re.sub(r"[^a-z0-9-]+", "-", s.lower()).strip("-")[:50]


# ---------------------------------------------------------------- downloads
def download_dataset(run, ref: str, dest: Path, timeout_s: int = 3 * 3600) -> list[Path]:
    """Download a dataset zip into dest (no unzip). Returns zip paths."""
    ensure_cli()
    dest.mkdir(parents=True, exist_ok=True)
    rc, out = run.exec(["kaggle", "datasets", "download", "-d", ref, "-p", str(dest)],
                       timeout_s=timeout_s, watch=dest, log_name=f"dl_{_slugify(ref)}")
    zips = sorted(dest.glob("*.zip"))
    if rc != 0 or not zips:
        raise RuntimeError(f"download failed for {ref} (rc={rc}): {out[-600:]}")
    return zips


def download_kernel_output(run, ref: str, dest: Path, timeout_s: int = 3 * 3600) -> list[Path]:
    """Download all output files of a kernel (e.g. the team's data-prep notebook)."""
    ensure_cli()
    dest.mkdir(parents=True, exist_ok=True)
    # The official `kaggle kernels output` only fetches the first page (~500 files) and
    # drops next_page_token (found 2026-12-22: team kernel has 7,767 files, CLI gave 500).
    import sys
    script = Path(__file__).with_name("kaggle_output_all.py")
    rc, out = run.exec([sys.executable, str(script), ref, str(dest)],
                       timeout_s=timeout_s, watch=dest, log_name=f"out_{_slugify(ref)}")
    files = [p for p in dest.rglob("*") if p.is_file() and not p.name.endswith(".part")]
    if rc != 0 or not files or "DONE " not in out:
        raise RuntimeError(f"kernel output failed for {ref} (rc={rc}): {out[-600:]}")
    return files


# ---------------------------------------------------------------- kernels
def push_script(run, name: str, code: str, *, gpu: bool = True, internet: bool = True,
                dataset_sources: tuple[str, ...] = (), kernel_sources: tuple[str, ...] = ()) -> str:
    """Push `code` as a private script kernel. Returns '<user>/<slug>'."""
    slug = _slugify(name)
    ref = f"{username()}/{slug}"
    d = env.scratch() / "kaggle_push" / slug
    if d.exists():
        shutil.rmtree(d)
    d.mkdir(parents=True)
    (d / "job.py").write_text(code, encoding="utf-8")
    meta = {"id": ref, "title": slug, "code_file": "job.py", "language": "python",
            "kernel_type": "script", "is_private": True, "enable_gpu": gpu,
            "enable_internet": internet, "dataset_sources": list(dataset_sources),
            "competition_sources": [], "kernel_sources": list(kernel_sources)}
    (d / "kernel-metadata.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
    rc, out = cli("kernels", "push", "-p", str(d), timeout=600)
    run.event("kaggle_push", ref=ref, rc=rc, output=out[-1500:], gpu=gpu,
              internet=internet, datasets=list(dataset_sources))
    run.save_text(f"kaggle/{slug}/job.py", code)
    if rc != 0:
        raise RuntimeError(f"kaggle kernels push failed: {out[-800:]}")
    m = re.search(r"kaggle\.com/code/([^/\s]+)/([^/\s?#]+)", out)
    if m and f"{m.group(1)}/{m.group(2)}" != ref:     # trust Kaggle's own URL (real account)
        run.warn("kaggle ref differs from KAGGLE_USERNAME; using the pushed URL",
                 configured=ref, actual=f"{m.group(1)}/{m.group(2)}")
        ref = f"{m.group(1)}/{m.group(2)}"
    print(f"   ↑ pushed {ref}")
    return ref


def status(ref: str) -> str:
    rc, out = cli("kernels", "status", ref, timeout=120)
    m = re.search(r'status\s+"?(?:KernelWorkerStatus\.)?([A-Za-z_]+)', out)
    if m:
        s = m.group(1).lower()
        for k in ("complete", "error", "cancel", "running", "queued"):
            if k in s:
                return k
    return f"unknown:{out[-200:]}"


def wait(run, ref: str, poll_s: int = 30, timeout_s: int = 12 * 3600) -> str:
    """Poll until final. Each poll counts as activity; the job deadline still applies."""
    t0, last, unknown_since = time.time(), None, None
    while True:
        s = status(ref)
        if s.startswith("unknown"):                 # dead-man for a kernel Kaggle can't find
            unknown_since = unknown_since or time.time()
            if time.time() - unknown_since > 6 * 60:
                run.warn("kaggle status unknown for 6 min; giving up", ref=ref, last=s)
                return "unknown"
        else:
            unknown_since = None
        if s != last:
            run.event("kaggle_status", ref=ref, status=s)
            print(f"   kaggle {ref}: {s}")
            last = s
        run.state["message"] = f"kaggle {ref}: {s}"
        run.metric("kaggle_poll", ref=ref, status=s, waited_s=round(time.time() - t0))
        if s.startswith(FINAL):
            return s
        if time.time() - t0 > timeout_s:
            run.warn("kaggle wait timeout", ref=ref)
            return "timeout"
        for _ in range(poll_s // 5):
            time.sleep(5)
            run.check()


def pull_output(run, ref: str, rel: str = "kaggle_output") -> list[str]:
    dest = run.path(rel)
    files = download_kernel_output(run, ref, dest)
    names = sorted(str(p.relative_to(dest)) for p in files)
    run.event("kaggle_output", ref=ref, files=names[:200], n_files=len(names))
    print(f"   ↓ pulled {len(names)} file(s) from {ref}")
    return names


def wait_dataset_ready(run, ref: str, timeout_s: int = 3600) -> dict:
    """After create/version, Kaggle processes the upload; kernels can only use it once ready."""
    t0, last = time.time(), None
    while time.time() - t0 < timeout_s:
        rc, out = cli("datasets", "status", ref, timeout=120)
        s = out.strip().splitlines()[-1].strip().lower() if out.strip() else f"rc={rc}"
        if s != last:
            run.event("kaggle_dataset_status", ref=ref, status=s)
            print(f"   dataset {ref}: {s}")
            last = s
        run.touch()
        if "ready" in s:
            return {"status": "ready", "waited_s": round(time.time() - t0)}
        transient = any(k in s for k in ("403", "404", "forbidden", "not found"))
        if transient and time.time() - t0 < 20 * 60:     # right after create Kaggle answers 403 for a while
            pass
        elif "error" in s or "fail" in s:
            raise RuntimeError(f"dataset {ref} processing failed: {out[-500:]}")
        for _ in range(6):
            time.sleep(5)
            run.check()
    raise TimeoutError(f"dataset {ref} not ready after {timeout_s}s")


# ---------------------------------------------------------------- datasets (upload)
def upload_dataset(run, folder: Path, slug: str, title: str, message: str) -> str:
    """Create (first time) or version a private Kaggle dataset from `folder`."""
    ensure_cli()
    slug = _slugify(slug)
    ref = f"{username()}/{slug}"
    meta = {"title": title, "id": ref, "licenses": [{"name": "other"}]}
    (Path(folder) / "dataset-metadata.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
    rc, out = cli("datasets", "status", ref, timeout=120)
    exists = rc == 0 and "not found" not in out.lower() and "404" not in out
    cmd = (["kaggle", "datasets", "version", "-p", str(folder), "-m", message, "-r", "zip"] if exists
           else ["kaggle", "datasets", "create", "-p", str(folder), "-r", "zip"])
    rc, out = run.exec(cmd, timeout_s=4 * 3600, log_name=f"upload_{slug}")
    run.event("kaggle_dataset", ref=ref, action="version" if exists else "create", rc=rc,
              output=out[-1500:])
    if rc != 0:
        raise RuntimeError(f"kaggle dataset upload failed: {out[-800:]}")
    return ref
