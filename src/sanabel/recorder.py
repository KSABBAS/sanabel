"""Run recorder: complete records, live heartbeat, dead-man switches, resumable steps.

runs/<run_id>/
    run.json          identity: job, params, code version, timestamps, final status
    status.json       live heartbeat (stage, progress, ETA, idle seconds), every few seconds
    events.jsonl      every stage start/end, step skip/done, warning, error, dead-man trip
    log.txt           everything printed during the run (stdout + stderr)
    env.json          hardware + software snapshot
    pip_freeze.txt    exact package versions
    nvidia_smi.txt    GPU snapshot at start
    tables/*.csv      metrics tables (gpu, system, stages, steps, ledger, ...)
    artifacts/        JSON results, figures (PNG + SVG), reports
    summary.md        human-readable summary
registry/runs.csv     one line per run across the whole project
state/<job_key>.json  completed steps of a job (survives crashes / Colab disconnects)

Dead-man switches
    * idle switch: if nothing reports activity (event / metric / progress / touch / exec
      output growth) for `stall_s` seconds, the run is tripped.
    * deadline switch: if the job runs longer than `max_hours`, the run is tripped.
    Tripping records the reason, writes status, and interrupts the main thread, so the
    launcher can retry the job; finished steps are skipped on retry.
"""
from __future__ import annotations

import _thread
import contextlib
import csv
import datetime as dt
import io
import json
import os
import shutil
import subprocess
import sys
import threading
import time
import traceback
from pathlib import Path

from . import env


def now_iso() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def stamp() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y%m%d-%H%M%S")


def fmt_secs(s: float | None) -> str:
    if s is None:
        return "?"
    s = int(s)
    h, rem = divmod(s, 3600)
    m, sec = divmod(rem, 60)
    return f"{h}h{m:02d}m{sec:02d}s" if h else f"{m}m{sec:02d}s"


class DeadmanTripped(Exception):
    pass


class _Tee(io.TextIOBase):
    def __init__(self, stream, path: Path, lock: threading.Lock, on_write):
        self.stream, self.path, self.lock, self.on_write = stream, path, lock, on_write

    def write(self, s):
        try:
            self.stream.write(s)
        except Exception:
            pass
        with self.lock:
            with open(self.path, "a", encoding="utf-8") as f:
                f.write(s)
        self.on_write()
        return len(s)

    def flush(self):
        try:
            self.stream.flush()
        except Exception:
            pass


class Run:
    HEARTBEAT_S = 15
    TELEMETRY_S = 15
    WATCHDOG_S = 10
    DEFAULT_STALL_S = 20 * 60

    def __init__(self, job: str, params: dict | None = None, job_id: str | None = None,
                 job_key: str | None = None, root: Path | None = None,
                 capture_output: bool = True, max_hours: float | None = None,
                 stall_s: float | None = None):
        self.job = job
        self.params = params or {}
        self.job_id = job_id
        self.job_key = job_key or job_id or job
        self.root = Path(root or env.root())
        base = f"{job_id + '_' if job_id else ''}{job}_{stamp()}"
        self.id, n = base, 1
        while (self.root / "runs" / self.id).exists():
            n += 1
            self.id = f"{base}-{n}"
        self.dir = self.root / "runs" / self.id
        for sub in ("tables", "artifacts"):
            (self.dir / sub).mkdir(parents=True, exist_ok=True)
        self.t0 = time.time()
        self.summary: dict = {}
        self._io_lock = threading.Lock()
        self._csv_headers: dict[str, list[str]] = {}
        self._stop = threading.Event()
        self._stage_stack: list[tuple[str, float, float | None]] = []
        self._last_activity = time.time()
        self.default_stall_s = stall_s or self.DEFAULT_STALL_S
        self.deadline = self.t0 + max_hours * 3600 if max_hours else None
        self.tripped: str | None = None
        self.state = {
            "run_id": self.id, "job": job, "job_id": job_id, "status": "running",
            "stage": None, "progress": None, "message": "", "idle_s": 0,
            "started": now_iso(), "updated": now_iso(), "elapsed": "0m00s",
        }
        # persistent step checkpoints (per job key, not per run)
        self._ckpt_path = self.root / "state" / f"{self.job_key}.json"
        self._ckpt = self._load_ckpt()

        self._orig = (sys.stdout, sys.stderr)
        if capture_output:
            sys.stdout = _Tee(sys.stdout, self.dir / "log.txt", self._io_lock, self.touch)
            sys.stderr = _Tee(sys.stderr, self.dir / "log.txt", self._io_lock, self.touch)

        self._write_json(self.dir / "run.json", self._identity())
        self.snapshot_env()
        self.event("run_start", job=job, params=self.params, resumed_steps=sorted(self._ckpt))
        self._write_status()
        for target in (self._heartbeat, self._telemetry, self._watchdog):
            threading.Thread(target=target, daemon=True).start()
        print(f"▶ run {self.id} started" +
              (f" (resuming: {len(self._ckpt)} step(s) already done)" if self._ckpt else ""))

    # ------------------------------------------------------------------ identity
    def _code_version(self) -> dict:
        try:
            return json.loads((self.root / "code" / "code_version.json").read_text(encoding="utf-8"))
        except Exception:
            return {}

    def _identity(self) -> dict:
        cv = self._code_version()
        return {"run_id": self.id, "job": self.job, "job_id": self.job_id, "job_key": self.job_key,
                "params": self.params, "env": env.ENV, "started": self.state["started"],
                "code_version": cv.get("version"), "git_commit": cv.get("git_commit")}

    def snapshot_env(self) -> None:
        self._write_json(self.dir / "env.json", env.system_info())
        _, out = env.run_cmd([sys.executable, "-m", "pip", "freeze"], timeout=120)
        (self.dir / "pip_freeze.txt").write_text(out, encoding="utf-8")
        if shutil.which("nvidia-smi"):
            _, out = env.run_cmd(["nvidia-smi"], timeout=30)
            (self.dir / "nvidia_smi.txt").write_text(out, encoding="utf-8")

    # ------------------------------------------------------------------ writing
    @staticmethod
    def _write_json(path: Path, obj) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(path.suffix + ".tmp")
        tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
        os.replace(tmp, path)

    def path(self, rel: str) -> Path:
        p = self.dir / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        return p

    def save_json(self, rel: str, obj) -> Path:
        p = self.path(f"artifacts/{rel}")
        self._write_json(p, obj)
        self.event("artifact", path=f"artifacts/{rel}")
        return p

    def save_text(self, rel: str, text: str) -> Path:
        p = self.path(f"artifacts/{rel}")
        p.write_text(text, encoding="utf-8")
        self.event("artifact", path=f"artifacts/{rel}")
        return p

    def save_fig(self, fig, name: str, dpi: int = 160) -> None:
        for ext in ("png", "svg"):
            fig.savefig(self.path(f"artifacts/figures/{name}.{ext}"), dpi=dpi, bbox_inches="tight")
        self.event("figure", name=name)

    def event(self, kind: str, **data) -> None:
        rec = {"ts": now_iso(), "t": round(time.time() - self.t0, 3), "kind": kind,
               "stage": self.state.get("stage"), **data}
        with self._io_lock:
            with open(self.dir / "events.jsonl", "a", encoding="utf-8") as f:
                f.write(json.dumps(rec, ensure_ascii=False, default=str) + "\n")
        self.touch()

    def metric(self, table: str, **row) -> None:
        """Append one row to tables/<table>.csv. Columns are fixed by the first row;
        later unknown keys go into an 'extra' JSON column so nothing is lost."""
        row = {"ts": now_iso(), "t": round(time.time() - self.t0, 3), **row}
        path = self.dir / "tables" / f"{table}.csv"
        with self._io_lock:
            header = self._csv_headers.get(table)
            new = header is None
            if new:
                header = list(row.keys()) + ["extra"]
                self._csv_headers[table] = header
            extra = {k: v for k, v in row.items() if k not in header}
            out = {k: row.get(k, "") for k in header if k != "extra"}
            out["extra"] = json.dumps(extra, ensure_ascii=False, default=str) if extra else ""
            with open(path, "a", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=header)
                if new:
                    w.writeheader()
                w.writerow(out)
        if table not in ("gpu", "system"):
            self.touch()

    def write_table(self, table: str, rows: list[dict]) -> Path:
        """Write a whole table at once (for large tables like ledgers)."""
        path = self.dir / "tables" / f"{table}.csv"
        if rows:
            keys = list(dict.fromkeys(k for r in rows for k in r))
            with open(path, "w", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=keys)
                w.writeheader()
                w.writerows(rows)
        self.event("table", name=table, rows=len(rows))
        return path

    # ------------------------------------------------------------------ activity / dead-man
    def touch(self) -> None:
        self._last_activity = time.time()

    def _current_stall_limit(self) -> float | None:
        for _, _, stall in reversed(self._stage_stack):
            if stall:
                return stall
        return self.default_stall_s

    def _trip(self, reason: str) -> None:
        if self.tripped:
            return
        self.tripped = reason
        self.state["message"] = f"DEADMAN: {reason}"
        try:
            self.event("deadman_trip", reason=reason)
            self._write_status()
        except Exception:
            pass
        print(f"\n💀 dead-man switch: {reason}")
        _thread.interrupt_main()

    def _watchdog(self) -> None:
        while not self._stop.wait(self.WATCHDOG_S):
            idle = time.time() - self._last_activity
            self.state["idle_s"] = int(idle)
            limit = self._current_stall_limit()
            if limit and idle > limit:
                self._trip(f"no activity for {int(idle)}s (limit {int(limit)}s) "
                           f"in stage '{self.state.get('stage')}'")
            if self.deadline and time.time() > self.deadline:
                self._trip(f"job deadline exceeded ({fmt_secs(time.time() - self.t0)})")

    def check(self) -> None:
        """Call inside long loops: raises if the dead-man switch tripped."""
        if self.tripped:
            raise DeadmanTripped(self.tripped)

    # ------------------------------------------------------------------ stages & steps
    @contextlib.contextmanager
    def stage(self, name: str, stall_s: float | None = None, **info):
        t = time.time()
        self._stage_stack.append((name, t, stall_s))
        self.state["stage"] = name
        self.state["progress"] = None
        self.event("stage_start", name=name, stall_s=stall_s, **info)
        print(f"── {name}")
        ok = False
        try:
            yield
            ok = True
        finally:
            dur = time.time() - t
            self._stage_stack.pop()
            self.metric("stages", stage=name, seconds=round(dur, 3), ok=ok)
            self.event("stage_end", name=name, seconds=round(dur, 3), ok=ok)
            self.state["stage"] = self._stage_stack[-1][0] if self._stage_stack else None
            print(f"   {'✓' if ok else '✗'} {name} ({fmt_secs(dur)})")

    def _load_ckpt(self) -> dict:
        try:
            return json.loads(self._ckpt_path.read_text(encoding="utf-8"))
        except Exception:
            return {}

    def is_done(self, name: str) -> bool:
        return name in self._ckpt

    def step(self, name: str, fn, stall_s: float | None = None, **info):
        """Run fn() once per job key. If it already completed in an earlier attempt,
        skip it and return the stored result. fn's return value must be JSON-serializable."""
        if name in self._ckpt:
            self.event("step_skip", name=name, done_at=self._ckpt[name].get("done_at"))
            print(f"⏭  {name} (checkpoint {self._ckpt[name].get('done_at')})")
            return self._ckpt[name].get("result")
        with self.stage(name, stall_s=stall_s, **info):
            result = fn()
        self._ckpt[name] = {"done_at": now_iso(), "run_id": self.id, "result": result}
        self._write_json(self._ckpt_path, self._ckpt)
        self.event("step_done", name=name)
        return result

    def progress(self, done: int, total: int | None = None, **extra) -> None:
        stage_t0 = self._stage_stack[-1][1] if self._stage_stack else self.t0
        el = time.time() - stage_t0
        rate = done / el if el > 0 and done else None
        eta = (total - done) / rate if (rate and total) else None
        self.state["progress"] = {
            "done": done, "total": total,
            "pct": round(100 * done / total, 1) if total else None,
            "rate_per_s": round(rate, 2) if rate else None,
            "eta": fmt_secs(eta) if eta is not None else None, **extra}
        self.touch()
        self.check()

    def note(self, message: str) -> None:
        self.state["message"] = message
        self.event("note", message=message)
        print("•", message)

    def warn(self, message: str, **data) -> None:
        self.event("warning", message=message, **data)
        print("⚠", message)

    # ------------------------------------------------------------------ subprocess with heartbeat
    def exec(self, cmd: list[str], timeout_s: float = 3600, watch: Path | None = None,
             log_name: str | None = None) -> tuple[int, str]:
        """Run a command; activity = its output growing or `watch` (file/dir) growing.
        Hard timeout kills it. Dead-man interrupts also kill it."""
        log_path = self.path(f"artifacts/exec/{log_name or Path(cmd[0]).name}_{stamp()}.log")
        self.event("exec_start", cmd=cmd[:6], timeout_s=timeout_s, log=str(log_path.name))
        t0, last_size, last_print = time.time(), -1, time.time()
        with open(log_path, "w", encoding="utf-8") as lf:
            p = subprocess.Popen(cmd, stdout=lf, stderr=subprocess.STDOUT, text=True)
            try:
                while p.poll() is None:
                    time.sleep(5)
                    size = log_path.stat().st_size + (env.dir_size(watch) if watch else 0)
                    if size != last_size:
                        last_size = size
                        self.touch()
                    if time.time() - last_print >= 60:     # visible pulse in the Colab cell
                        last_print = time.time()
                        print(f"   … {' '.join(cmd[1:3])} شغال · {fmt_secs(time.time() - t0)} · "
                              f"{(env.dir_size(watch) if watch else 0) / 1e6:,.0f} MB", flush=True)
                    self.check()
                    if time.time() - t0 > timeout_s:
                        p.kill()
                        self.event("exec_timeout", cmd=cmd[:6], seconds=round(time.time() - t0))
                        raise TimeoutError(f"{cmd[:3]} exceeded {timeout_s}s")
            finally:
                if p.poll() is None:
                    p.kill()
        out = log_path.read_text(encoding="utf-8", errors="replace")
        self.event("exec_end", cmd=cmd[:6], rc=p.returncode, seconds=round(time.time() - t0, 1))
        return p.returncode, out

    # ------------------------------------------------------------------ background
    def _write_status(self) -> None:
        self.state["updated"] = now_iso()
        self.state["elapsed"] = fmt_secs(time.time() - self.t0)
        try:
            self._write_json(self.dir / "status.json", self.state)
        except Exception:
            pass

    def _heartbeat(self) -> None:
        while not self._stop.wait(self.HEARTBEAT_S):
            self._write_status()

    def _telemetry(self) -> None:
        has_smi = shutil.which("nvidia-smi") is not None
        q = ("index,name,utilization.gpu,utilization.memory,memory.used,memory.total,"
             "temperature.gpu,power.draw")
        try:
            import psutil
        except Exception:
            psutil = None
        while not self._stop.wait(self.TELEMETRY_S):
            try:
                if has_smi:
                    code, out = env.run_cmd(["nvidia-smi", f"--query-gpu={q}",
                                             "--format=csv,noheader,nounits"], timeout=20)
                    if code == 0:
                        for line in out.strip().splitlines():
                            v = [x.strip() for x in line.split(",")]
                            if len(v) >= 8:
                                self.metric("gpu", gpu=v[0], name=v[1], util_pct=v[2],
                                            mem_util_pct=v[3], mem_used_mb=v[4],
                                            mem_total_mb=v[5], temp_c=v[6], power_w=v[7])
                if psutil:
                    vm = psutil.virtual_memory()
                    self.metric("system", cpu_pct=psutil.cpu_percent(),
                                ram_used_gb=round(vm.used / 1e9, 2), ram_pct=vm.percent,
                                disk_free_gb=round(shutil.disk_usage(str(env.scratch())).free / 1e9, 2))
            except Exception:
                pass

    # ------------------------------------------------------------------ finish
    def finish(self, status: str = "ok", error: str | None = None) -> None:
        self._stop.set()
        dur = time.time() - self.t0
        self.state.update(status=status, stage=None, message=error or self.state.get("message", ""))
        self._write_status()
        ident = self._identity()
        ident.update(ended=now_iso(), seconds=round(dur, 1), status=status,
                     error=error, deadman=self.tripped, summary=self.summary)
        self._write_json(self.dir / "run.json", ident)
        self.event("run_end", status=status, seconds=round(dur, 1), error=error)
        self._write_summary_md(status, dur, error)
        self._append_registry(status, dur)
        sys.stdout, sys.stderr = self._orig
        print(f"{'✅' if status == 'ok' else '❌'} run {self.id} {status} in {fmt_secs(dur)}")

    def _write_summary_md(self, status: str, dur: float, error: str | None) -> None:
        lines = [f"# Run `{self.id}`", "",
                 f"- **Job:** `{self.job}` (job id `{self.job_id}`, key `{self.job_key}`)",
                 f"- **Status:** {status}" + (f" · dead-man: {self.tripped}" if self.tripped else ""),
                 f"- **Started:** {self.state['started']} · **Duration:** {fmt_secs(dur)}",
                 f"- **Env:** {env.ENV}", ""]
        if self.params:
            lines += ["## Params", "```json", json.dumps(self.params, indent=1, ensure_ascii=False), "```", ""]
        if self.summary:
            lines += ["## Summary", "```json",
                      json.dumps(self.summary, indent=1, ensure_ascii=False, default=str), "```", ""]
        if error:
            lines += ["## Error", "```", error[-4000:], "```", ""]
        (self.dir / "summary.md").write_text("\n".join(lines), encoding="utf-8")

    def _append_registry(self, status: str, dur: float) -> None:
        reg = self.root / "registry" / "runs.csv"
        reg.parent.mkdir(parents=True, exist_ok=True)
        new = not reg.exists()
        gi = env.gpu_info()
        row = {"run_id": self.id, "job": self.job, "job_id": self.job_id, "status": status,
               "started": self.state["started"], "ended": now_iso(), "seconds": round(dur, 1),
               "env": env.ENV, "gpu": "+".join(d["name"] for d in gi.get("devices", [])) or "none",
               "deadman": self.tripped or "",
               "summary": json.dumps(self.summary, ensure_ascii=False, default=str)[:2000]}
        with open(reg, "a", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(row.keys()))
            if new:
                w.writeheader()
            w.writerow(row)


def format_exc() -> str:
    return traceback.format_exc()
