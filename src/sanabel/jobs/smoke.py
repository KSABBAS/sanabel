"""Smoke test: verifies every connection the project needs, end to end.

Checks: Kaggle credentials, internet, local GPU (info only), Kaggle API, access to
the team's data-prep notebook, Drive write, open model weights (DINOv2 via
torch.hub source on GitHub, no account needed), optional R2, and a real Kaggle GPU
kernel pushed from Colab whose output is pulled back into this run on Drive.
"""
from __future__ import annotations

import json
import urllib.request

from .. import env, kaggle_bridge

TEAM_KERNEL = "kareem0111985/preparing-graduation-project-data"

KAGGLE_PROBE = r'''
import json, platform, subprocess, urllib.request
info = {"python": platform.python_version()}
try:
    import torch
    info["torch"] = torch.__version__
    info["cuda"] = torch.cuda.is_available()
    info["gpus"] = [torch.cuda.get_device_name(i) for i in range(torch.cuda.device_count())]
except Exception as e:
    info["torch_error"] = repr(e)
try:
    info["nvidia_smi"] = subprocess.run(["nvidia-smi"], capture_output=True, text=True).stdout
except Exception as e:
    info["nvidia_smi"] = repr(e)
try:
    urllib.request.urlopen("https://github.com", timeout=15)
    info["internet"] = True
except Exception as e:
    info["internet"] = repr(e)
json.dump(info, open("/kaggle/working/kaggle_env.json", "w"), indent=1)
print(json.dumps({k: v for k, v in info.items() if k != "nvidia_smi"}, indent=1))
'''


def _check(run, name: str, ok: bool, detail: str = "", required: bool = True) -> bool:
    run.metric("checks", check=name, ok=bool(ok), required=required, detail=str(detail)[:500])
    run.summary.setdefault("checks", {})[name] = {"ok": bool(ok), "required": required}
    print(("✅" if ok else ("❌" if required else "➖")), name, "|", detail)
    return ok


def _url_ok(url: str) -> tuple[bool, str]:
    try:
        urllib.request.urlopen(url, timeout=20)
        return True, "reachable"
    except Exception as e:
        return False, repr(e)


def run(run, kaggle_dispatch: bool = True, check_r2: bool = False) -> None:
    with run.stage("credentials"):
        has_user = bool(env.secret("KAGGLE_USERNAME"))
        has_key = bool(env.secret("KAGGLE_API_TOKEN") or env.secret("KAGGLE_KEY"))
        _check(run, "kaggle_credentials", has_user and has_key,
               "present" if has_user and has_key else
               "missing: Colab Secrets KAGGLE_USERNAME + KAGGLE_KEY, or Drive Sanabel/secrets/kaggle.json")

    with run.stage("internet"):
        for name, url in (("github", "https://github.com"),
                          ("fb_weights", "https://dl.fbaipublicfiles.com/dinov2/dinov2_vitl14/dinov2_vitl14_pretrain.pth")):
            ok, d = _url_ok(url) if name == "github" else _head_ok(url)
            _check(run, f"net:{name}", ok, d, required=(name == "github"))

    with run.stage("gpu"):
        gi = env.gpu_info()
        _check(run, "gpu_local", bool(gi.get("cuda")),
               [d["name"] for d in gi.get("devices", [])] or "no GPU (fine for this job)", required=False)

    with run.stage("kaggle_api", stall_s=600):
        rc, out = kaggle_bridge.cli("datasets", "list", "-s", "wheat disease", timeout=180)
        _check(run, "kaggle_api", rc == 0, " / ".join(out.splitlines()[:3]))
        run.save_text("kaggle_datasets_wheat.txt", out)
        rc, out = kaggle_bridge.cli("kernels", "status", TEAM_KERNEL, timeout=180)
        _check(run, "team_kernel_access", rc == 0, out[-300:])

    with run.stage("drive_write"):
        p = run.save_json("drive_probe.json", {"ok": True, "run": run.id})
        _check(run, "drive_write", p.exists(), str(p))

    if check_r2:
        with run.stage("r2"):
            _check(run, "r2", _r2_roundtrip(run), "put/get/delete", required=False)

    if kaggle_dispatch:
        def gpu_kernel():
            ref = kaggle_bridge.push_script(run, "sanabel-smoke", KAGGLE_PROBE, gpu=True)
            st = kaggle_bridge.wait(run, ref, poll_s=20, timeout_s=40 * 60)
            files = kaggle_bridge.pull_output(run, ref)
            kj = run.dir / "kaggle_output" / "kaggle_env.json"
            info = json.loads(kj.read_text(encoding="utf-8")) if kj.exists() else {}
            return {"status": st, "files": len(files),
                    **{k: info.get(k) for k in ("gpus", "cuda", "torch", "internet")}}
        with run.stage("kaggle_gpu_kernel", stall_s=15 * 60):
            try:
                r = gpu_kernel()
                run.summary["kaggle_kernel"] = r
                _check(run, "kaggle_gpu_kernel", r["status"] == "complete" and bool(r.get("cuda")),
                       json.dumps(r), required=False)
            except Exception as e:
                _check(run, "kaggle_gpu_kernel", False,
                       f"{e!r} | لو المشكلة GPU: الحساب محتاج توثيق برقم موبايل", required=False)

    checks = run.summary.get("checks", {})
    run.summary["required_ok"] = all(v["ok"] for v in checks.values() if v["required"])
    run.summary["failed"] = [k for k, v in checks.items() if not v["ok"]]
    run.note(f"smoke: required_ok={run.summary['required_ok']} failed={run.summary['failed']}")
    if not run.summary["required_ok"]:
        raise RuntimeError(f"required checks failed: {run.summary['failed']}")


def _head_ok(url: str) -> tuple[bool, str]:
    try:
        req = urllib.request.Request(url, method="HEAD")
        r = urllib.request.urlopen(req, timeout=20)
        return True, f"HTTP {r.status}, {int(r.headers.get('Content-Length', 0)) / 1e9:.2f} GB"
    except Exception as e:
        return False, repr(e)


def _r2_roundtrip(run) -> bool:
    try:
        import boto3
    except ImportError:
        env.pip_install("boto3")
        import boto3
    from botocore.config import Config
    try:
        cfg = Config(signature_version="s3v4", request_checksum_calculation="when_required",
                     response_checksum_validation="when_required")
    except TypeError:
        cfg = Config(signature_version="s3v4")
    try:
        c = boto3.client("s3", endpoint_url=f"https://{env.secret('R2_ACCOUNT_ID')}.r2.cloudflarestorage.com",
                         aws_access_key_id=env.secret("R2_ACCESS_KEY_ID"),
                         aws_secret_access_key=env.secret("R2_SECRET_ACCESS_KEY"),
                         region_name="auto", config=cfg)
        b, k = env.secret("R2_BUCKET"), f"smoke/{run.id}.txt"
        c.put_object(Bucket=b, Key=k, Body=b"ok")
        ok = c.get_object(Bucket=b, Key=k)["Body"].read() == b"ok"
        c.delete_object(Bucket=b, Key=k)
        return ok
    except Exception as e:
        run.warn("r2 failed", error=repr(e))
        return False
