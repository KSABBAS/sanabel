"""False alarms of the released phone model (E28) on healthy leaves from a country it never saw
(Bangladesh, source S19). This is the figure quoted in the limitations of the paper.

    python scripts/false_alarms.py data/predictions_E28_ext2.csv.gz
"""
import collections
import csv
import gzip
import sys

path = sys.argv[1] if len(sys.argv) > 1 else "data/predictions_E28_ext2.csv.gz"
with (gzip.open if path.endswith(".gz") else open)(path, "rt", encoding="utf-8-sig") as f:
    healthy = [r for r in csv.DictReader(f) if r["source"] == "S19" and r["label"] == "healthy"]
wrong = [r for r in healthy if r["pred"] != "healthy"]
print(f"healthy leaves: {len(healthy)} | predicted as diseased: {len(wrong)} ({100 * len(wrong) / len(healthy):.0f}%)")
print(f"with confidence above 0.9: {sum(float(r['conf']) > 0.9 for r in wrong)}")
for name, n in collections.Counter(r["pred"] for r in wrong).most_common():
    print(f"  as {name}: {n}")
