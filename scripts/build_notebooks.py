"""Build .ipynb notebooks from percent-format sources.

Source files live in notebooks/src/*.py and use cell markers:
    # %%              -> code cell
    # %% [markdown]   -> markdown cell (each line starts with "# ")

Usage:
    python scripts/build_notebooks.py [--drive "G:/My Drive/Sanabel/notebooks"]

Only the standard library is used, so nothing needs to be installed.
"""
from __future__ import annotations

import argparse
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "notebooks" / "src"
OUT = ROOT / "notebooks"


def parse_cells(text: str) -> list[dict]:
    cells: list[dict] = []
    kind, buf = None, []

    def flush():
        if kind is None:
            return
        lines = buf[:]
        while lines and not lines[-1].strip():
            lines.pop()
        while lines and not lines[0].strip():
            lines.pop(0)
        if not lines:
            return
        if kind == "markdown":
            lines = [l[2:] if l.startswith("# ") else l.lstrip("#") for l in lines]
            cells.append({"cell_type": "markdown", "metadata": {}, "source": _join(lines)})
        else:
            cells.append({
                "cell_type": "code", "metadata": {}, "execution_count": None,
                "outputs": [], "source": _join(lines),
            })

    for line in text.splitlines():
        stripped = line.strip()
        if stripped.startswith("# %%"):
            flush()
            kind = "markdown" if "[markdown]" in stripped else "code"
            buf = []
        elif kind is not None:
            buf.append(line)
    flush()
    return cells


def _join(lines: list[str]) -> list[str]:
    return [l + "\n" for l in lines[:-1]] + [lines[-1]]


def build(src: Path) -> Path:
    nb = {
        "cells": parse_cells(src.read_text(encoding="utf-8")),
        "metadata": {
            "kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"},
            "language_info": {"name": "python"},
            "accelerator": "GPU",
        },
        "nbformat": 4,
        "nbformat_minor": 5,
    }
    out = OUT / (src.stem + ".ipynb")
    out.write_text(json.dumps(nb, ensure_ascii=False, indent=1), encoding="utf-8")
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--drive", help="also copy built notebooks to this folder")
    args = ap.parse_args()
    built = [build(p) for p in sorted(SRC.glob("*.py"))]
    for b in built:
        print("built", b.relative_to(ROOT))
    if args.drive:
        dest = Path(args.drive)
        dest.mkdir(parents=True, exist_ok=True)
        for b in built:
            shutil.copy2(b, dest / b.name)
            print("copied", dest / b.name)


if __name__ == "__main__":
    main()
