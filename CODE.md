# The source code, from raw downloads to the phone model

**How it ran.** A Google Colab notebook on CPU (`notebooks/SANABEL_LAUNCHER.ipynb`) was the controller. It read a
job queue (`control/next.json`, with the parameters of every job), ran each job from the copy of the code on
Google Drive (`scripts/sync_to_drive.py`), and sent the training jobs to Kaggle (2× Tesla T4).

| step | code | jobs |
|---|---|---|
| 0. The team's first data preparation (source S0), on Kaggle | `notebooks/team/preparing-graduation-project-data.ipynb` | |
| 1. Download, inventory and cleaning: unreadable and tiny files, label mapping, SHA-1 and dHash duplicates, conflicting labels | `src/sanabel/jobs/data_audit.py` | J0003 (9 sources), J0013 (18 sources) |
| 2. Leakage analysis, sensitivity to the duplicate threshold | `src/sanabel/jobs/analysis.py`, `scripts/dedup_sensitivity.py` | J0006 |
| 3. Leakage-controlled splits, the random split used for comparison, held-out countries | `src/sanabel/jobs/package.py` | J0004, J0007, J0014 |
| 4. Training: 29 experiments, distillation, phone-camera degradations, calibration, ONNX export | `src/sanabel/kaggle_scripts/train_kernel.py`, `src/sanabel/jobs/train.py` (send and collect), `experiments/kaggle_runs/` (each batch exactly as it ran) | J0005, J0008, J0010, J0011, J0015, J0016 |
| 5. Statistics: bootstrap intervals, McNemar tests, cascade, per-source and severity results, near-duplicate check, false alarms | `src/sanabel/jobs/posthoc.py`, `posthoc_v2.py`, `scripts/false_alarms.py` | J0009, J0012, J0017 |
| 6. Android app | `app/` | built on GitHub Actions |
| 7. Figures, tables, documents, website | `scripts/` | |

The pipeline itself (queue, logging, resume, stall protection, Kaggle transfer): `src/sanabel/launcher.py`,
`recorder.py`, `queue_guard.py`, `env.py`, `kaggle_bridge.py`, `kaggle_output_all.py`, `jobs/smoke.py`.

## Data the code runs on (`data/`)

No images are redistributed; these files list them.

| file | contents |
|---|---|
| `ledger.csv.gz`, `ledger_v2.csv.gz` | one row per image (9 and 18 sources): path, hashes, label, duplicate cluster, decision |
| `pairs.csv.gz` | candidate duplicate pairs and their dHash distance (9 sources) |
| `splits.csv`, `splits_v2.csv.gz` | the leakage-controlled splits |
| `splits_naive.csv.gz` | the random split used to measure the inflation |
| `predictions_E28_ext2.csv.gz` | predictions of the released model on the held-out countries |

## Running it

- **Recompute the audit numbers with no setup:** the public [Kaggle notebook](https://www.kaggle.com/code/ksabbas/sanabel-wheat-disease-duplicate-audit).
- **Threshold sensitivity:** `python scripts/dedup_sensitivity.py`
- **False alarms in Bangladesh:** `python scripts/false_alarms.py`
- **Licences of the sources:** `python scripts/check_licences.py` (needs the Kaggle CLI, signed in)
- **The whole pipeline:** needs Google Drive and a Kaggle account. Put `KAGGLE_USERNAME` and `KAGGLE_API_TOKEN` in
  `Sanabel/secrets/secrets.json` on your own Drive (no keys are included here), copy the code with
  `scripts/sync_to_drive.py`, and run the launcher notebook. `requirements.txt` lists the training versions.

The scripts that draw figures and build documents read the result files the jobs wrote to our Drive; those result
files are not part of this code.
