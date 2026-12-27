# The training scripts exactly as they ran on Kaggle

Each file is the script the pipeline sent to Kaggle (2× T4) for one batch, unmodified: the configuration of
every experiment is at the top (`CONFIG`), followed by the training code of that date.
The current version of the code is `src/sanabel/kaggle_scripts/train_kernel.py`.

| file | experiments | data package |
|---|---|---|
| `batch1_E01-E18.py` | E01–E18 | `sanabel-clean` (E11: the random split, `sanabel-naive2`) |
| `batch2_E19-E24.py` | E19–E24 | `sanabel-clean` |
| `batch3_E25-E29.py` | E25–E29, plus X runs that only re-evaluate earlier weights | `sanabel-v2` |

The released phone model is E28 (batch 3), distilled from E26.
