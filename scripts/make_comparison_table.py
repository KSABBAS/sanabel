"""Write Appendix A of the paper: every training experiment in one table, straight from the result files.

    python scripts/make_comparison_table.py
"""
import csv
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
D = Path("G:/My Drive/Sanabel")
RES = D / "results"
PAPER = REPO / "paper/sanabel_paper_en.md"

WHAT = {"E01": "EfficientNetV2-S", "E02": "SigLIP2, linear probe", "E03": "BioCLIP 2, linear probe",
        "E04": "DINOv2-L, linear probe", "E05": "DINOv2-B", "E06": "DINOv2-L (expert)", "E07": "MobileNetV4-M + KD",
        "E08": "MobileNetV4-M", "E09": "MobileNetV4-S + KD", "E10": "MobileNetV4-S", "E11": "EfficientNetV2-S, random split",
        "E12": "source identification, all classes", "E13": "source identification, healthy only",
        "E14": "16-px image border only", "E15": "EfficientNetV2-S, 10% of data", "E16": "EfficientNetV2-S, 25% of data",
        "E17": "EfficientNetV2-S, 50% of data", "E18": "team 3-class data only", "E19": "MobileNetV4-M + robust KD",
        "E20": "MobileNetV4-M, robust, no KD", "E21": "MobileNetV4-S + robust KD", "E22": "EfficientNet-B0 + robust KD",
        "E23": "EfficientNetV2-S + robust KD", "E24": "MobileNetV4-M + robust KD, 40 epochs",
        "E25": "EfficientNet-B0, v2 data, KD from E06", "E26": "DINOv2-L, v2 data (expert)",
        "E27": "EfficientNetV2-S, v2 data", "E28": "EfficientNet-B0, v2 data, KD from E26 (released)"}
NOTE = {"E11": "different test set (random split)", "E12": "predicts the source, not the disease",
        "E13": "predicts the source, not the disease", "E18": "3 classes only"}


def rows(p):
    with open(p, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def num(v):
    return f"{float(v):.3f}" if v not in (None, "", "None", "nan") else "–"


def main():
    res = {}
    for d in ("posthoc", "posthoc_b2"):
        for r in rows(RES / d / "results_ci.csv"):
            res[r["exp"]] = {"params": r["params_m"], "n": r["test_n"], "test": r["test_f1"], "s10": r["ext_test_f1"]}
    by = rows(RES / "posthoc_v2/ext2_by_source.csv")
    print("sets:", sorted({r["set"] for r in by}))
    v2 = {(r["exp"], r["set"]): r for r in by}
    for e in ("E25", "E26", "E27", "E28"):
        t, x = v2.get((e, "test")), v2.get((e, "ext_test"))
        params = next((res[k]["params"] for k in {"E25": ["E22"], "E26": ["E06"], "E27": ["E01"], "E28": ["E22"]}[e]), "")
        res[e] = {"params": params, "n": t["n"] if t else "", "test": t["macro_f1"] if t else None,
                  "s10": x["macro_f1"] if x else None}
    out = ["## Appendix: all experiments", "",
           "Every training experiment, as recorded in the result files. Internal = leakage-controlled test split (E11 uses "
           "its own random split); S10 = the unseen source; Turkey and Bangladesh = sources held out of the v2 data. "
           "All values are macro-F1. E29 is the embedding-similarity check for residual leakage (§7.10), not a model.", "",
           "| exp | experiment | params (M) | internal | S10 | Turkey | Bangladesh | note |", "|---|---|---|---|---|---|---|---|"]
    for e in sorted(res, key=lambda k: int(k[1:])):
        r = res[e]
        src = {"E22": "E22", "E06": "E06"}.get(e, e)
        tr = v2.get((e, "ext2:S12")) or v2.get(("X" + e[1:], "ext2:S12"))
        bd = v2.get((e, "ext2:S19")) or v2.get(("X" + e[1:], "ext2:S19"))
        out.append(f"| {e} | {WHAT.get(e, src)} | {float(r['params']):.1f} | {num(r['test'])} | {num(r['s10'])} | "
                   f"{num(tr['macro_f1']) if tr else '–'} | {num(bd['macro_f1']) if bd else '–'} | {NOTE.get(e, '')} |")
    # per-class recall of the released model and its teacher, from their saved predictions
    base = D / "runs/J0016_train_collect_20261222-145021/kaggle_output/out"
    preds = {e: {"test": rows(base / e / "preds_test.csv"), "s10": rows(base / e / "preds_ext_test.csv")} for e in ("E28", "E26")}

    def recall(rs, c):
        m = [r for r in rs if r["label"] == c]
        return f"{sum(r['pred'] == c for r in m) / len(m):.2f} ({len(m)})" if m else "–"
    out += ["", "Recall per class for the released model (E28) and its teacher (E26); image counts in brackets.", "",
            "| class | E28 internal | E26 internal | E28 S10 | E26 S10 |", "|---|---|---|---|---|"]
    for c in sorted({r["label"] for r in preds["E28"]["test"]}):
        out.append(f"| {c.replace('_', ' ')} | {recall(preds['E28']['test'], c)} | {recall(preds['E26']['test'], c)} | "
                   f"{recall(preds['E28']['s10'], c)} | {recall(preds['E26']['s10'], c)} |")
    block = "\n".join(out) + "\n\n"
    t = PAPER.read_text(encoding="utf-8")
    t = re.sub(r"## Appendix: all experiments\n.*?(?=## )", "", t, flags=re.S)
    t = t.replace("## Appendix: reproducibility", block + "## Appendix: reproducibility")
    PAPER.write_text(t, encoding="utf-8")
    print(f"{len(res)} experiments written")
    print("\n".join(out[6:]))


if __name__ == "__main__":
    main()
