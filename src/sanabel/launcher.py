"""The launcher: the only entry point the user runs (from one Colab cell).

    from sanabel import launcher; launcher.serve()

serve() is a worker loop: it reloads the code from Drive, reads
Sanabel/control/next.json (written by Claude), runs every pending job, then waits
for new jobs. Claude can queue work at any time; the user does nothing.

Guarantees
- A job that finished OK never runs again (keyed by id@rev).
- A failed or stalled job is retried automatically (max_attempts, with backoff);
  finished steps inside it are skipped (checkpoints in Sanabel/state/).
- If Colab dies mid-job, the next launch resumes from the last finished step.
- Stale code (Drive not synced yet) is detected and waited out.
- Dead-man switches: per-step idle limit, per-job deadline (in recorder), and an
  idle worker switch (serve stops after max_idle_h without new jobs).
"""
from __future__ import annotations

import importlib
import json
import sys
import time
from pathlib import Path

from . import env
from .recorder import DeadmanTripped, Run, format_exc, now_iso

JOBS = {
    "smoke": "sanabel.jobs.smoke:run",
    "data_audit": "sanabel.jobs.data_audit:run",
    "package": "sanabel.jobs.package:run",
    "train": "sanabel.jobs.train:run",
    "train_collect": "sanabel.jobs.train:collect",
    "analysis": "sanabel.jobs.analysis:run",
    "posthoc": "sanabel.jobs.posthoc:run",
    "posthoc_v2": "sanabel.jobs.posthoc_v2:run",
}


def _load_job(name: str):
    target = JOBS.get(name)
    if not target:
        raise KeyError(f"unknown job '{name}'. known: {sorted(JOBS)}")
    mod, fn = target.split(":")
    return getattr(importlib.import_module(mod), fn)


def _key(j: dict) -> str:
    return f"{j['id']}@{j.get('rev', 1)}"


def _history(path: Path) -> list[dict]:
    out = []
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            try:
                out.append(json.loads(line))
            except Exception:
                pass
    return out


def _append_history(path: Path, rec: dict) -> None:
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec, ensure_ascii=False) + "\n")


def _banner(cv: dict) -> None:
    print("═" * 64)
    print(f" 🌾 Sanabel launcher · env={env.ENV} · code={cv.get('version', '?')} "
          f"({cv.get('git_commit', '?')})")
    print("═" * 64)


def main(verbose_idle: bool = True) -> str:
    """Run pending jobs once. Returns: ran | idle | failed | blocked | stale | stopped | nocontrol."""
    env.mount_drive()
    root = env.root()
    ctl_dir = root / "control"
    ctl_dir.mkdir(parents=True, exist_ok=True)
    try:
        cv = json.loads((root / "code" / "code_version.json").read_text(encoding="utf-8"))
    except Exception:
        cv = {}

    ctl_path = ctl_dir / "next.json"
    if not ctl_path.exists():
        if verbose_idle:
            _banner(cv)
            print("مفيش شغل في الطابور.")
        return "nocontrol"
    spec = json.loads(ctl_path.read_text(encoding="utf-8"))

    want = spec.get("code_version")
    if want and want != cv.get("version"):
        if verbose_idle:
            print(f"⏳ الكود لسه بيتزامن (موجود {cv.get('version')}، والمطلوب {want}). هحاول تاني بعد شوية.")
        return "stale"

    hist_path = ctl_dir / "history.jsonl"
    hist = _history(hist_path)
    ok_keys = {h["key"] for h in hist if h.get("status") == "ok"}
    attempts: dict[str, int] = {}
    for h in hist:
        if h.get("status") in ("error", "stalled"):
            attempts[h["key"]] = attempts.get(h["key"], 0) + 1

    queue = spec.get("queue", [])
    pending = [j for j in queue
               if _key(j) not in ok_keys and attempts.get(_key(j), 0) < j.get("max_attempts", 3)]
    exhausted = [j for j in queue
                 if _key(j) not in ok_keys and attempts.get(_key(j), 0) >= j.get("max_attempts", 3)]
    present = env.export_secrets()
    kaggle_ok = bool(present.get("KAGGLE_USERNAME") and (present.get("KAGGLE_KEY") or present.get("KAGGLE_API_TOKEN")))
    waiting = [j for j in pending if j.get("requires", {}).get("kaggle_auth") and not kaggle_ok]
    pending = [j for j in pending if j not in waiting]
    if waiting and not pending:
        if verbose_idle:
            _banner(cv)
            print("🔐 مستني مفاتيح Kaggle عشان: " + ", ".join(f"{_key(j)}:{j['job']}" for j in waiting))
            print("   →", env.secret_help() or "مش لاقيها")
            print("   ضيف KAGGLE_USERNAME وKAGGLE_KEY في Colab Secrets 🔑 وفعّل Notebook access لكل واحد،"
                  "\n   أو ارفع kaggle.json على الدرايف في Sanabel/secrets/kaggle.json."
                  "\n   مش محتاج تعيد تشغيل حاجة: الـ worker بيشيّك كل دقيقة، وهيبدأ لوحده أول ما يلاقيها.")
        return "waiting"
    if not pending:
        if verbose_idle:
            _banner(cv)
            if exhausted:
                print("🛠 jobs فشلت بعد كل المحاولات، ومستنية إصلاح من Claude: "
                      + ", ".join(_key(j) for j in exhausted))
            else:
                print("✅ مفيش شغل جديد. مستني Claude يحط شغل في الطابور.")
        return "idle"

    _banner(cv)
    print(f"📋 {len(pending)} job(s): " + ", ".join(f"{_key(j)}:{j['job']}" for j in pending))
    if spec.get("note"):
        print("📝", spec["note"])
    print("🔑 secrets:", ", ".join(k for k, v in present.items() if v) or "none")
    if not kaggle_ok:
        print("   ⚠ مفاتيح Kaggle ناقصة →", env.secret_help() or "مش لاقيها",
              "\n   (البديل: ارفع kaggle.json على الدرايف في Sanabel/secrets/kaggle.json)")
    if waiting:
        print("🔐 مستنيين المفاتيح (هيشتغلوا لوحدهم بعدين): " + ", ".join(_key(j) for j in waiting))

    overall = "ran"
    for j in pending:
        key = _key(j)
        req = j.get("requires", {})
        after = [k for k in req.get("after", []) if k not in ok_keys]
        if after:                      # a job never runs before the jobs it depends on succeeded
            print(f"⏳ {key} مستني {', '.join(after)} يخلصوا بنجاح الأول.")
            continue
        if req.get("gpu") and not env.gpu_info().get("cuda"):
            print(f"🛑 {key} محتاج GPU: Runtime ← Change runtime type ← T4 GPU، وبعدين شغّل الخلية تاني.")
            return "blocked"

        max_attempts = j.get("max_attempts", 3)
        while attempts.get(key, 0) < max_attempts:
            n = attempts.get(key, 0) + 1
            print(f"\n▶▶ {key} ({j['job']}) · attempt {n}/{max_attempts}")
            _append_history(hist_path, {"key": key, "id": j["id"], "job": j["job"],
                                        "status": "started", "attempt": n, "ts": now_iso()})
            run = Run(j["job"], j.get("params", {}), job_id=j["id"], job_key=key, root=root,
                      max_hours=j.get("max_hours"), stall_s=j.get("stall_s"))
            status, err = "ok", None
            try:
                _load_job(j["job"])(run, **j.get("params", {}))
            except (KeyboardInterrupt, DeadmanTripped):
                if run.tripped:
                    status, err = "stalled", f"dead-man: {run.tripped}"
                else:
                    status, err = "stopped", "stopped by user"
            except Exception:
                status, err = "error", format_exc()
                print(err)
            finally:
                run.finish(status, err)
            _append_history(hist_path, {"key": key, "id": j["id"], "job": j["job"], "status": status,
                                        "attempt": n, "run_id": run.id, "ts": now_iso(),
                                        "error": (err or "")[-500:]})
            if status == "ok":
                ok_keys.add(key)
                break
            if status == "stopped":
                print("⏹ اتوقف بإيدك. شغّل الخلية تاني وهيكمّل من آخر checkpoint.")
                return "stopped"
            attempts[key] = n
            if n < max_attempts:
                wait = 30 * n
                print(f"🔁 هيعيد المحاولة بعد {wait} ثانية (الخطوات اللي خلصت مش هتتعاد).")
                time.sleep(wait)
        else:
            overall = "failed"
            print(f"❌ {key} فشل {max_attempts} مرات. Claude هيقرا السجل ويصلحه، والـ worker مستني.")
            if not j.get("continue_on_error"):
                return overall
    if overall == "ran":
        print("\n🎉 كل الشغل اللي في الطابور خلص. Claude بيقرا النتايج من الدرايف.")
    return overall


def serve(poll_s: int = 60, max_idle_h: float = 8.0) -> None:
    """Worker loop. Reloads code from Drive every cycle, so new jobs and code
    fixes from Claude are picked up without touching Colab."""
    env.mount_drive()
    code_dir = str(env.root() / "code")
    if code_dir not in sys.path:
        sys.path.insert(0, code_dir)
    last_work = time.time()
    first = True
    while True:
        for m in [m for m in list(sys.modules) if m == "sanabel" or m.startswith("sanabel.")]:
            del sys.modules[m]
        try:
            fresh = importlib.import_module("sanabel.launcher")
            status = fresh.main(verbose_idle=first)
        except KeyboardInterrupt:
            print("⏹ الـ worker اتوقف.")
            return
        except Exception:
            print("⚠ launcher error:\n" + format_exc())
            status = "error"
        first = False
        if status in ("ran", "failed"):
            last_work = time.time()
            first = True
        if status in ("blocked", "stopped"):
            return
        idle_h = (time.time() - last_work) / 3600
        if idle_h > max_idle_h:
            print(f"💤 dead-man: مفيش شغل جديد بقاله {max_idle_h} ساعة، والـ worker وقف. شغّل الخلية تاني وقت ما تحب.")
            return
        try:
            time.sleep(poll_s)
        except KeyboardInterrupt:
            print("⏹ الـ worker اتوقف.")
            return
