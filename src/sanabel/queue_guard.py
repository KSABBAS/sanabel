"""Guard against stale in-memory queues.

launcher.main() reads control/next.json once and then runs its whole pending list. If
Claude replaces a job (e.g. J0004@1 -> J0004@2) while an earlier job is still running,
the old key would still run. Job modules call superseded(run) first: if their key is no
longer in next.json they return immediately (recorded as ok + superseded), and the next
launcher cycle runs the current queue.
"""
from __future__ import annotations

import json


def superseded(run) -> bool:
    try:
        spec = json.loads((run.root / "control" / "next.json").read_text(encoding="utf-8"))
        keys = {f"{j['id']}@{j.get('rev', 1)}" for j in spec.get("queue", [])}
    except Exception:
        return False
    if run.job_key in keys:
        return False
    run.summary["superseded"] = True
    run.note(f"{run.job_key} is no longer in control/next.json -> skipped (superseded)")
    print(f"⏭ {run.job_key} اتشال من الطابور (فيه نسخة أحدث)، فهيتخطى. الدورة الجاية هتشغّل الطابور الجديد.")
    return True
