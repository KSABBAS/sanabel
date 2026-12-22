"""train: run a batch of experiments on a Kaggle GPU kernel, driven from Colab.

Steps (each checkpointed, so a Colab disconnect never re-pushes or loses a run):
  render   -> kernel script = CONFIG + kaggle_scripts/train_kernel.py
  push     -> private Kaggle script kernel (GPU, internet) with the data package attached
  wait     -> poll status (Kaggle keeps running even if Colab dies; resume keeps polling)
  pull     -> kernel output (metrics, histories, predictions, weights, logs) into this run
  collect  -> results table + figures + copy to Drive results/<exp_id>/
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

from .. import env, kaggle_bridge
from ..queue_guard import superseded

KERNEL_SRC = Path(__file__).resolve().parent.parent / "kaggle_scripts" / "train_kernel.py"


def _dataset_ref(dataset: str) -> str:
    if "/" in dataset:
        return dataset
    meta = env.root() / "data" / "packages" / f"{dataset}.kaggle.json"
    if not meta.exists():
        raise FileNotFoundError(f"no Kaggle dataset recorded for package '{dataset}' ({meta})")
    return json.loads(meta.read_text(encoding="utf-8"))["ref"]


def _extra_ref(run, name: str) -> str:
    """Like _dataset_ref, but if the package job uploaded the dataset and then failed only
    on the readiness check (Kaggle answers 403 for a while after create), poll here."""
    try:
        return _dataset_ref(name)
    except FileNotFoundError:
        if "/" in name or not (env.root() / "data" / "packages" / name / "manifest.json").exists():
            raise
    import time
    ref = f"{kaggle_bridge.username()}/{name}"
    for _ in range(20):
        rc, out = kaggle_bridge.cli("datasets", "status", ref, timeout=120)
        if out.strip() and "ready" in out.strip().splitlines()[-1].lower():
            (env.root() / "data" / "packages" / f"{name}.kaggle.json").write_text(
                json.dumps({"ref": ref, "run_id": run.id, "status": "ready", "found_by": "train"}), encoding="utf-8")
            run.note(f"extra dataset {ref} is ready (found by train)")
            return ref
        run.touch()
        time.sleep(30)
    raise FileNotFoundError(f"{ref} not ready on Kaggle")


def _batch_file(kernel: str) -> Path:
    return env.root() / "results" / "_batches" / f"{kernel}.json"


def run(run, experiments: list, dataset: str = "sanabel-data", kernel: str = "sanabel-train",
        deadline_h: float = 10.5, wait_h: float = 12.0, seed: int = 42, kernel_sources: list | None = None,
        extra_datasets: list | None = None, wait: bool = True) -> None:
    """wait=False: push and return (the Colab worker stays free for CPU jobs); a later
    `train_collect` job with the same kernel name waits, pulls and collects."""
    if superseded(run):
        return
    ref_ds = _dataset_ref(dataset)
    extra = []
    for x in extra_datasets or []:            # optional packages never block the main batch
        try:
            extra.append(_extra_ref(run, x))
        except FileNotFoundError as ex:
            run.warn(f"extra dataset {x} not available; experiments using it will fail alone", error=str(ex))
    config = {"experiments": experiments, "deadline_h": deadline_h, "seed": seed, "dataset": ref_ds,
              "extra_datasets": extra, "run_id": run.id}
    code = "import json\nCONFIG = json.loads(r'''" + json.dumps(config) + "''')\n\n" + \
        KERNEL_SRC.read_text(encoding="utf-8")
    run.save_json("kernel_config.json", config)
    print(f"   dataset: {ref_ds} {extra or ''} | experiments: {[e['id'] for e in experiments]}")

    pushed = run.step("push", lambda: {"ref": kaggle_bridge.push_script(
        run, kernel, code, gpu=True, internet=True, dataset_sources=[ref_ds] + extra,
        kernel_sources=kernel_sources or [])}, stall_s=10 * 60)
    ref = pushed["ref"]
    run.summary["kernel"] = ref
    bf = _batch_file(kernel)
    bf.parent.mkdir(parents=True, exist_ok=True)
    bf.write_text(json.dumps({"ref": ref, "kernel": kernel, "push_run": run.id, "experiments": experiments,
                              "config": config}, indent=1), encoding="utf-8")
    if not wait:
        run.note(f"pushed {ref}; collect later with job train_collect(kernel='{kernel}')")
        print(f"   🚀 {ref} اترفع على Kaggle. والـ worker فاضي للشغل التاني، وtrain_collect هيجمع النتايج.")
        return
    _wait_and_collect(run, ref, experiments, wait_h)


def collect(run, kernel: str, wait_h: float = 12.0) -> None:
    """Job `train_collect`: wait for a kernel pushed with wait=False, then pull + collect."""
    if superseded(run):
        return
    b = json.loads(_batch_file(kernel).read_text(encoding="utf-8"))
    run.summary["kernel"] = b["ref"]
    run.summary["push_run"] = b["push_run"]
    _wait_and_collect(run, b["ref"], b["experiments"], wait_h)


def _wait_and_collect(run, ref: str, experiments: list, wait_h: float) -> None:
    def wait():
        st = kaggle_bridge.wait(run, ref, poll_s=60, timeout_s=int(wait_h * 3600))
        if st in ("timeout", "unknown"):
            raise RuntimeError(f"kernel {ref} wait ended with {st}")
        return {"status": st}
    st = run.step("wait", wait, stall_s=20 * 60)
    run.summary["kernel_status"] = st["status"]

    def pull():
        names = kaggle_bridge.pull_output(run, ref, rel="kaggle_output")
        return {"files": len(names)}
    run.step("pull", pull, stall_s=30 * 60)
    out = run.dir / "kaggle_output" / "out"
    if not out.exists():                              # output layout fallback
        cand = list((run.dir / "kaggle_output").rglob("summary.json"))
        out = cand[0].parent if cand else out
    rows = []
    results_root = env.root() / "results"
    for e in experiments:
        d = out / e["id"]
        st_e = json.loads((d / "status.json").read_text()) if (d / "status.json").exists() else {"status": "missing"}
        m = json.loads((d / "metrics.json").read_text()) if (d / "metrics.json").exists() else {}
        row = {"exp": e["id"], "kind": e["kind"], "model": e.get("model") or e.get("backbone"),
               "status": st_e.get("status"), "minutes": round((st_e.get("seconds") or 0) / 60, 1),
               "params_m": round((m.get("params") or 0) / 1e6, 1), "epochs": m.get("epochs_run"),
               "best_epoch": m.get("best_epoch"), "val_f1": m.get("val", {}).get("macro_f1"),
               "test_f1": m.get("test", {}).get("macro_f1"), "test_acc": m.get("test", {}).get("accuracy"),
               "test_ece": m.get("test", {}).get("ece"), "ext_f1": m.get("ext_test", {}).get("macro_f1"),
               "ext2_f1": m.get("ext2", {}).get("macro_f1"), "test_new_f1": m.get("test_new", {}).get("macro_f1"),
               "weights_exp": m.get("weights_exp"), "repro_delta": m.get("reproduction_delta"),
               "temperature": m.get("temperature"), "bs1_ms": (m.get("latency") or {}).get("bs1_ms"),
               "bs32_img_s": (m.get("latency") or {}).get("bs32_img_s"), "stopped": m.get("stopped_reason")}
        rows.append(row)
        if st_e.get("status") == "error":
            run.warn(f"{e['id']} failed on Kaggle", error=st_e.get("error", "")[-800:])
        if d.exists():                                # results/<exp>/ = latest metrics (no weights)
            dst = results_root / e["id"]
            dst.mkdir(parents=True, exist_ok=True)
            for f in d.iterdir():
                if f.suffix in (".json", ".csv") and f.stat().st_size < 50_000_000:
                    shutil.copy2(f, dst / f.name)
            (dst / "source_run.txt").write_text(run.id, encoding="utf-8")
    run.write_table("results", rows)
    for f in ("summary.json", "env.json", "gpu_telemetry.csv"):
        if (out / f).exists():
            shutil.copy2(out / f, run.path(f"artifacts/{f}"))
    _figures(run, out, experiments)
    run.summary["results"] = {r["exp"]: {"status": r["status"], "test_f1": r["test_f1"], "ext_f1": r["ext_f1"],
                                         "ext2_f1": r["ext2_f1"]}
                              for r in rows}
    for r in rows:
        print(f"   {r['exp']:5s} {r['status']:8s} test_f1={r['test_f1']} ext_f1={r['ext_f1']} "
              f"({r['model']}, {r['minutes']}m)")
    if all(r["status"] != "ok" for r in rows):
        raise RuntimeError("no experiment succeeded on Kaggle")


def _figures(run, out: Path, experiments: list) -> None:
    import csv
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    hs = {}
    for e in experiments:
        h = out / e["id"] / "history.csv"
        if h.exists():
            with open(h, newline="") as f:
                hs[e["id"]] = list(csv.DictReader(f))
    if hs:
        fig, ax = plt.subplots(1, 2, figsize=(12, 4))
        for k, rows in hs.items():
            ep = [int(r["epoch"]) for r in rows]
            ax[0].plot(ep, [float(r["train_loss"]) for r in rows], label=k)
            ax[1].plot(ep, [float(r["val_macro_f1"]) for r in rows], label=k)
        ax[0].set_title("train loss"); ax[1].set_title("val macro-F1")
        ax[0].legend(); ax[1].legend()
        run.save_fig(fig, "training_curves")
        plt.close(fig)
    tel = out / "gpu_telemetry.csv"
    if tel.exists():
        with open(tel, newline="") as f:
            rows = [r for r in csv.DictReader(f) if r.get("t_min") not in (None, "t_min")]
        if rows:
            fig, ax = plt.subplots(figsize=(12, 3.5))
            for g in sorted({r["gpu"] for r in rows}):
                rr = [r for r in rows if r["gpu"] == g]
                ax.plot([float(r["t_min"]) for r in rr], [float(r["util_pct"]) for r in rr], label=f"GPU{g} util %")
            ax.set_xlabel("minutes"); ax.legend(); ax.set_title("Kaggle GPU utilization")
            run.save_fig(fig, "gpu_utilization")
            plt.close(fig)
