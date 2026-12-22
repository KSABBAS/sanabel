"""Put a trained ONNX model into the offline demo (site/model/).

usage: python scripts/install_demo_model.py [EXP]     (default: E07, the distilled MobileNetV4-M)

Finds results/<EXP>/source_run.txt on Drive -> runs/<run>/**/<EXP>/model.onnx, copies model.onnx and
onnx_meta.json into site/model/, and marks the meta with the experiment id and its test / external
macro-F1, so the demo banner states which model is running. Prints what it did; never invents numbers.
"""
import json
import shutil
import sys
from pathlib import Path

ROOT = Path(r"G:\My Drive\Sanabel")
SITE = Path(__file__).resolve().parents[1] / "site" / "model"


def main(exp: str = "E07") -> int:
    res = ROOT / "results" / exp
    src_run = (res / "source_run.txt").read_text(encoding="utf-8").strip() if (res / "source_run.txt").exists() else None
    if not src_run:
        print(f"no results/{exp}/source_run.txt yet: the batch has not been collected")
        return 1
    cands = sorted((ROOT / "runs").glob(f"{src_run}*/**/{exp}/model.onnx"))
    if not cands:
        print(f"no model.onnx for {exp} under runs/{src_run}*")
        return 1
    onnx = cands[0]
    meta = json.loads((onnx.parent / "onnx_meta.json").read_text(encoding="utf-8"))
    m = json.loads((res / "metrics.json").read_text(encoding="utf-8")) if (res / "metrics.json").exists() else {}
    meta.update({"exp": exp, "placeholder": False,
                 "test_macro_f1": (m.get("test") or {}).get("macro_f1"),
                 "ext_macro_f1": (m.get("ext_test") or {}).get("macro_f1"),
                 "source_run": src_run})
    SITE.mkdir(parents=True, exist_ok=True)
    tmp = SITE / "model.onnx.part"
    shutil.copy2(onnx, tmp)
    tmp.replace(SITE / "model.onnx")
    (SITE / "onnx_meta.json").write_text(json.dumps(meta, indent=1, ensure_ascii=False), encoding="utf-8")
    print(f"installed {exp}: {onnx.stat().st_size / 1e6:.1f} MB, {len(meta['classes'])} classes, "
          f"img {meta['img']}, T={meta.get('temperature')}, test F1={meta['test_macro_f1']}, ext F1={meta['ext_macro_f1']}")
    return 0


if __name__ == "__main__":
    sys.exit(main(*(sys.argv[1:2])))
