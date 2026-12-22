"""Runtime detection, paths, secrets and hardware info.

Works the same on Colab, Kaggle and a local machine.
Secrets are read from Colab Secrets (or Kaggle Secrets / env vars) and are
never printed or written to any log.
"""
from __future__ import annotations

import json
import os
import platform
import shutil
import subprocess
import sys
from pathlib import Path


def _detect() -> str:
    try:
        import google.colab  # noqa: F401
        return "colab"
    except ImportError:
        pass
    if os.path.exists("/kaggle/working"):
        return "kaggle"
    return "local"


ENV = _detect()

SECRET_NAMES = [
    "KAGGLE_USERNAME", "KAGGLE_KEY", "KAGGLE_API_TOKEN",
    "R2_ACCOUNT_ID", "R2_ACCESS_KEY_ID", "R2_SECRET_ACCESS_KEY", "R2_BUCKET",
]


def root() -> Path:
    """Project root on persistent storage (Google Drive)."""
    if os.environ.get("SANABEL_ROOT"):
        return Path(os.environ["SANABEL_ROOT"])
    if ENV == "colab":
        return Path("/content/drive/MyDrive/Sanabel")
    if ENV == "kaggle":
        return Path("/kaggle/working/Sanabel")
    return Path("G:/My Drive/Sanabel")


def scratch() -> Path:
    """Fast local disk for temporary work (not persistent)."""
    if ENV == "colab":
        p = Path("/content/scratch")
    elif ENV == "kaggle":
        p = Path("/kaggle/temp")
    else:
        p = Path(os.environ.get("SANABEL_SCRATCH", Path.home() / ".sanabel_scratch"))
    p.mkdir(parents=True, exist_ok=True)
    return p


def mount_drive() -> None:
    if ENV != "colab":
        return
    from google.colab import drive
    if not os.path.ismount("/content/drive"):
        drive.mount("/content/drive")


def _drive_secrets() -> dict:
    """Optional fallback: Sanabel/secrets/kaggle.json (the file Kaggle gives you)
    or Sanabel/secrets/secrets.json ({"NAME": "value"}). Never logged."""
    out: dict = {}
    d = root() / "secrets"
    try:
        kj = d / "kaggle.json"
        if kj.exists():
            k = json.loads(kj.read_text(encoding="utf-8"))
            out["KAGGLE_USERNAME"] = k.get("username")
            out["KAGGLE_KEY"] = k.get("key")
        sj = d / "secrets.json"
        if sj.exists():
            out.update(json.loads(sj.read_text(encoding="utf-8")))
    except Exception:
        pass
    return {k: v for k, v in out.items() if v}


SECRET_DIAG: dict[str, str] = {}   # name -> why it was not found (never the value)


def secret(name: str) -> str | None:
    if os.environ.get(name):
        return os.environ[name]
    try:
        if ENV == "colab":
            from google.colab import userdata
            v = userdata.get(name)
            if v:
                return v
            SECRET_DIAG[name] = "empty"
        elif ENV == "kaggle":
            from kaggle_secrets import UserSecretsClient
            v = UserSecretsClient().get_secret(name)
            if v:
                return v
    except Exception as e:
        SECRET_DIAG[name] = type(e).__name__
    return _drive_secrets().get(name)


def secret_help(names=("KAGGLE_USERNAME", "KAGGLE_KEY", "KAGGLE_API_TOKEN")) -> str:
    """Human hint for missing secrets, from the error type only."""
    hints = {"SecretNotFoundError": "مش موجود في Secrets (الاسم لازم يكون بالظبط كده)",
             "NotebookAccessError": "موجود بس Notebook access مش متفعّل ليه (الـ toggle جنب الاسم)",
             "empty": "موجود بس فاضي"}
    return " | ".join(f"{n}: {hints.get(SECRET_DIAG[n], SECRET_DIAG[n])}" for n in names if n in SECRET_DIAG)


def dir_size(p) -> int:
    """Total bytes under a file or directory (0 if missing)."""
    if p is None:
        return 0
    p = Path(p)
    try:
        if p.is_file():
            return p.stat().st_size
        return sum(f.stat().st_size for f in p.rglob("*") if f.is_file())
    except Exception:
        return 0


def export_secrets(names=SECRET_NAMES) -> dict[str, bool]:
    """Put available secrets into os.environ (for CLIs). Returns presence map only.
    Values exported by an earlier cycle are dropped first, so a changed secret
    (e.g. a fixed username in secrets.json) wins without restarting Python."""
    exported = os.environ.pop("SANABEL_EXPORTED", None)
    if exported is None and ENV == "colab":     # older code exported without a marker
        exported = ",".join(names)
    for n in (exported or "").split(","):
        if n:
            os.environ.pop(n, None)
    SECRET_DIAG.clear()
    present = {}
    for n in names:
        v = secret(n)
        present[n] = bool(v)
        if v:
            os.environ[n] = v
    os.environ["SANABEL_EXPORTED"] = ",".join(n for n, ok in present.items() if ok)
    return present


def gpu_info() -> dict:
    info: dict = {"cuda": False, "devices": []}
    try:
        import torch
        info["torch"] = torch.__version__
        info["cuda"] = bool(torch.cuda.is_available())
        info["cuda_version"] = torch.version.cuda
        for i in range(torch.cuda.device_count()):
            p = torch.cuda.get_device_properties(i)
            info["devices"].append({"index": i, "name": p.name,
                                    "mem_gb": round(p.total_memory / 1e9, 2)})
    except Exception as e:  # torch missing locally is fine
        info["error"] = repr(e)
    return info


def system_info() -> dict:
    info = {
        "env": ENV,
        "python": platform.python_version(),
        "platform": platform.platform(),
        "cpu_count": os.cpu_count(),
        "gpu": gpu_info(),
    }
    try:
        import psutil
        vm = psutil.virtual_memory()
        info["ram_gb"] = round(vm.total / 1e9, 2)
    except Exception:
        pass
    try:
        du = shutil.disk_usage(str(scratch()))
        info["scratch_disk_free_gb"] = round(du.free / 1e9, 2)
    except Exception:
        pass
    return info


def run_cmd(cmd: list[str], timeout: int = 120) -> tuple[int, str]:
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return p.returncode, (p.stdout + p.stderr)
    except Exception as e:
        return -1, repr(e)


def pip_install(*pkgs: str) -> None:
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", *pkgs], check=False)
