# Sanabel · سنابل

**How much of wheat disease recognition is real?**
An audit of 18 public datasets, a leakage-controlled benchmark, and a 16 MB model that diagnoses wheat diseases offline on a phone.

**[Website](https://ksabbas.github.io/sanabel/)** ·
**[Paper (PDF)](https://ksabbas.github.io/sanabel/downloads/Sanabel_Paper.pdf)** ·
**[Android app (APK)](https://ksabbas.github.io/sanabel/downloads/sanabel.apk)** ·
**[Reproduce the audit](https://www.kaggle.com/code/ksabbas/sanabel-wheat-disease-duplicate-audit)**

## Findings

| | |
|---|---|
| Readable public images that are duplicates | **66.8%** |
| Test images with a copy in training, under a random 70/15/15 split | **86.8%** |
| Same model, random split: internal test → unseen source | 0.939 → **0.734** |
| Same model, leakage-controlled split | 0.902 → **0.853** |
| Released phone model (EfficientNet-B0, 9 classes): internal / unseen source | 0.876 / 0.836 macro-F1 |

The model has not yet been tested on photos from Egyptian fields, and it misses most mild, early infections.
The full list of limitations is in the paper.

## Repository

| path | contents |
|---|---|
| `paper/` | the research paper (Markdown source) |
| `data/ledger.csv.gz` | one row per image: source, path, hashes, label, duplicate cluster and decision |
| `data/splits.csv` | the benchmark split |
| [`CODE.md`](CODE.md) | **start here**: which file did each step, from raw downloads to the phone model |
| `src/sanabel/` | audit, cleaning, packaging, training and analysis code |
| `experiments/kaggle_runs/` | the three training batches exactly as they ran |
| `notebooks/` | the controller notebook, the team's first data notebook, the public audit notebook |
| `control/next.json` | the job queue with every parameter |
| `scripts/` | figures, documents and website builders |
| `app/` | Flutter Android app |
| `site/` | the website, including the released ONNX model |

No third-party image sets are redistributed here. The sources are listed in the paper; the sample images on the
website come from datasets published under CC0, MIT and CC BY 4.0, with credits next to them.

## Team

Kareem Saeed Hassan · Shahd Fathy Ibrahim · Kareem Ahmed Saeed · Mohamed Hesham Abdelmottaleb · Hajar Mohamed El-Sayed

Supervisor: Dr. Ahmed Salah. Graduation project, Faculty of Computers and Artificial Intelligence, 2026.

## Licence

Code and released model weights: GPL-3.0 (part of the training data is GPL-3.0).
The paper and project reports are © the authors. Third-party components keep their own licences.
