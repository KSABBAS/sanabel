"""Sync the project code, launcher notebook and job queue to Google Drive.

    python scripts/sync_to_drive.py            # code + notebooks + control/next.json
    python scripts/sync_to_drive.py --dry-run  # show what would change

Writes Sanabel/code/code_version.json (version stamp + git commit + file hashes)
and stamps control/next.json with the same version, so the launcher refuses to
run a job against stale code that Drive has not finished syncing.
Only the standard library is used.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DRIVE = Path("G:/My Drive/Sanabel")


def git_commit() -> str:
    try:
        c = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT,
                           capture_output=True, text=True).stdout.strip()
        dirty = subprocess.run(["git", "status", "--porcelain"], cwd=ROOT,
                               capture_output=True, text=True).stdout.strip()
        return c + ("-dirty" if dirty else "")
    except Exception:
        return "unknown"


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()[:16]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--drive", default=str(DRIVE))
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    drive = Path(args.drive)
    if not drive.parent.exists():
        sys.exit(f"Drive folder not found: {drive.parent}")

    version = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%d-%H%M%S")
    src = ROOT / "src" / "sanabel"
    files = sorted(p for p in src.rglob("*.py") if "__pycache__" not in p.parts)
    manifest = {str(p.relative_to(src)).replace("\\", "/"): sha(p) for p in files}

    # 1) code
    dest = drive / "code" / "sanabel"
    print(f"code → {dest} ({len(files)} files)")
    if not args.dry_run:
        if dest.exists():
            shutil.rmtree(dest)  # only the synced package folder, never anything else
        for p in files:
            out = dest / p.relative_to(src)
            out.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(p, out)
        cv = {"version": version, "git_commit": git_commit(),
              "synced_at": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
              "files": manifest}
        (drive / "code" / "code_version.json").write_text(json.dumps(cv, indent=1), encoding="utf-8")

    # 2) notebooks (launcher at the Drive root for easy access)
    subprocess.run([sys.executable, str(ROOT / "scripts" / "build_notebooks.py")], check=True)
    launcher_nb = ROOT / "notebooks" / "SANABEL_LAUNCHER.ipynb"
    print(f"launcher → {drive / launcher_nb.name}")
    if not args.dry_run:
        shutil.copy2(launcher_nb, drive / launcher_nb.name)

    # 3) central work log
    wl = ROOT / "WORKLOG.md"
    if wl.exists():
        print(f"worklog → {drive / 'WORKLOG.md'}")
        if not args.dry_run:
            shutil.copy2(wl, drive / "WORKLOG.md")

    # 4) job queue
    ctl = ROOT / "control" / "next.json"
    if ctl.exists():
        spec = json.loads(ctl.read_text(encoding="utf-8"))
        spec["code_version"] = version
        print(f"control → {drive / 'control' / 'next.json'} "
              f"({[j['id'] for j in spec.get('queue', [])]})")
        if not args.dry_run:
            (drive / "control").mkdir(parents=True, exist_ok=True)
            (drive / "control" / "next.json").write_text(
                json.dumps(spec, indent=1, ensure_ascii=False), encoding="utf-8")
    print("version", version, "| commit", git_commit())


if __name__ == "__main__":
    main()
