"""How much do the audit numbers depend on the near-duplicate threshold (dHash Hamming distance 0, 4, 6)?

Reads the audit ledger and the candidate pairs written by sanabel.jobs.data_audit, rebuilds the duplicate
clusters at each threshold, and reports the duplicate share, the leakage of a random 70/15/15 split (mean of
5 seeds) and the leakage of the splits published with the datasets.

    python scripts/dedup_sensitivity.py --ledger data/ledger.csv.gz --pairs data/pairs.csv.gz
"""
import argparse
import collections
import csv
import gzip
import json
import random


def read(path):
    opener = gzip.open if path.endswith(".gz") else open
    with opener(path, "rt", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--ledger", default="data/ledger.csv.gz")
    ap.add_argument("--pairs", default="data/pairs.csv.gz")
    ap.add_argument("--out", default="dedup_sensitivity.json")
    args = ap.parse_args()

    ok = [r for r in read(args.ledger) if r.get("status") == "ok" and r.get("cluster")]
    pairs = read(args.pairs)
    index = {r["key"]: i for i, r in enumerate(ok)}

    def roots(threshold):
        parent = list(range(len(ok)))

        def find(a):
            while parent[a] != a:
                parent[a] = parent[parent[a]]
                a = parent[a]
            return a

        first = {}
        for i, r in enumerate(ok):                     # identical pixels always belong together
            k = r["pixel_sha1"]
            if k in first:
                parent[find(i)] = find(first[k])
            else:
                first[k] = i
        for p in pairs:
            if int(p["distance"]) <= threshold and p["key_a"] in index and p["key_b"] in index:
                a, b = find(index[p["key_a"]]), find(index[p["key_b"]])
                if a != b:
                    parent[max(a, b)] = min(a, b)
        return [find(i) for i in range(len(ok))]

    out = {"ok_images": len(ok), "by_threshold": {}}
    by_source = collections.defaultdict(list)
    for i, r in enumerate(ok):
        by_source[r["source"]].append(i)
    mapped = [i for i, r in enumerate(ok) if r["label"] != "unmapped"]
    for threshold in (0, 4, 6):
        root = roots(threshold)
        leaks = []
        for seed in range(5):
            idx = mapped[:]
            random.Random(seed).shuffle(idx)
            n = len(idx)
            test, train = idx[:int(.15 * n)], idx[int(.30 * n):]
            seen = {root[i] for i in train}
            leaks.append(100 * sum(root[i] in seen for i in test) / len(test))
        published = []
        for source, ids in sorted(by_source.items()):
            seen = {root[i] for i in ids if ok[i]["split_hint"] == "train"}
            if not seen:
                continue
            for part in ("val", "test"):
                ev = [i for i in ids if ok[i]["split_hint"] == part]
                if ev:
                    published.append({"source": source, "split": part, "n": len(ev),
                                      "leaked_pct": round(100 * sum(root[i] in seen for i in ev) / len(ev), 1)})
        unique = len(set(root))
        row = {"unique": unique, "dup_pct": round(100 * (1 - unique / len(ok)), 1),
               "naive_leak_pct": round(sum(leaks) / len(leaks), 1), "published": published}
        out["by_threshold"][str(threshold)] = row
        print(f"distance <= {threshold}: unique {unique} | duplicates {row['dup_pct']}% | random-split leakage {row['naive_leak_pct']}%")
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=1)


if __name__ == "__main__":
    main()
