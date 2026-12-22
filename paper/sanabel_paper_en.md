# How Much of Wheat Disease Recognition Is Real? Auditing 18 Public Datasets, and a Distilled Model That Runs Offline

**Kareem Saeed Hassan, Shahd Fathy Ibrahim, Kareem Ahmed Saeed, Mohamed Hesham Abdelmottaleb, Hajar Mohamed El-Sayed**

Supervisor: Dr. Ahmed Salah. Faculty of Computers and Artificial Intelligence.

---

## Abstract

Image classifiers for plant disease routinely report 95–99% accuracy, yet audits in other crops have shown that much of this accuracy comes from duplicate images shared between training and test sets and from source-specific backgrounds, rather than from the disease itself. We present the first such audit for **wheat leaf and head diseases**. We collected nine public datasets (51,155 image files), matched every image against every other with pixel hashes and 64-bit perceptual hashes (dHash), and recorded a decision and a reason for each file.

Using only identical or re-encoded copies (dHash distance 0), the conservative criterion we report throughout:
- **66.8%** of readable images are duplicates.
- A conventional random 70/15/15 split leaves **86.8%** of test images with a copy in the training set.
- The test split published with the largest source is **77.5%** contained in its own training split.
- **3,208** images carry contradictory labels across sources.
- Two of the nine datasets are, almost entirely, subsets of a third.
- Only three of eight datasets carry a licence that clearly permits redistribution.

From the audit we derive a leakage-controlled benchmark with nine classes. Its external test set is the only source that is almost disjoint from the others. On this benchmark:
- **Internal accuracy saturates at about 20 M parameters.** EfficientNetV2-S, DINOv2-B and DINOv2-L reach macro-F1 0.902, 0.909 and 0.904, and the differences are not significant (McNemar p ≈ 0.5).
- **Accuracy on the unseen source keeps rising with size**: 0.853, 0.877, 0.921 (p < 10⁻⁵).
- **The same model trained on a naive random split reports 0.939 but reaches only 0.734 on the unseen source.** That is a 20.5-point gap, against 4.9 points with the clean split, and the naive model is significantly *worse* on the unseen source.
- Distilling DINOv2-L into MobileNetV4 students does not raise internal accuracy, but it significantly improves accuracy on the unseen source (+2.2 and +6.0 points).
- A cascade that sends only the least confident 20% of images to the expert recovers three quarters of the gap.
- Small models are fragile under phone-like degradations. Distilling with randomised degradations during training fixes this without loss on clean images, including on two degradations never seen in training.
- **The final 4 M-parameter student (EfficientNet-B0, 16 MB) reaches 0.873 internal and 0.823 external macro-F1.** That is within 3 points of the 20 M saturation point, and as robust as the 304 M expert at 64-px resolution. With a cascade that defers 17% of images, it reaches 0.898.
- **The released student (E28)**, distilled from an expert retrained on 12,503 images from more sources, reaches 0.876 internal and 0.836 external macro-F1, and improves significantly on field images from Turkey, a country never used in training.
- An embedding-based check finds residual near-duplicates that dHash misses. Removing them lowers internal scores by 1–2 points and leaves external scores unchanged.

We then extended the audit to nine more public sources (18 in total, 82,973 files). **Two documented research collections turned out to be byte-for-byte inside Kaggle compilations already in our training pool**: 93% of WFD2020 and all 999 public images of the John Innes Centre set. Two more Kaggle datasets were 100% copies. On three truly independent field sources from three countries, held out under a pre-registered protocol:
- The expert trained on the expanded data improves by 6.7 points on Turkey and 7.6 on Bangladesh (p < 10⁻⁵), with no change on the original tests. The small student improves only when its *teacher* is trained on the expanded data.
- Every model detects moderate and severe yellow rust almost perfectly, but misses most mild, early infections (26–61% recall for the expert). We report this as the main open limitation.

We release the audit ledger, the benchmark index, the code, the distilled model, and an offline in-browser demo.

---

## 1. Introduction

Wheat is Egypt's most strategic food crop. The country imported about 13.2 Mt in 2025 [1], while domestic production exceeds 10 Mt [2]. Rusts are among the most damaging wheat diseases worldwide:
- Stripe rust alone is estimated to cost about US$979 M per year [3], and all rusts together about US$2.9 B [4].
- In Egyptian epidemic years, susceptible cultivars lost 10–40% of yield [5, 6].
- Field studies further show that yield loss per feddan can be predicted from final disease severity [6].

Early, cheap diagnosis is therefore valuable, and smartphone-based recognition is an obvious candidate.

The published literature suggests the problem is largely solved, with accuracies near 99%. Several audits outside wheat cast doubt on such numbers:
- Noyan [7] showed that a classifier trained on **8 background pixels** of PlantVillage images reached 49% accuracy, against 2.6% chance. The same paper recalls a drop from 99% to 31% when models meet images from other sources.
- A leakage audit of a banana nutrient-deficiency dataset found 27.1% of test images contaminated by training images [10].
- A grape benchmark found one popular dataset fully contained in another [9].
- Cross-dataset studies report macro-F1 collapsing from about 0.95 to 0.2–0.7 on external images [11].
- CropCop [8] rejected an original split after finding 3,233 cross-split duplicate relations, and noted that a small MobileNetV4 nearly matched a much larger reference model.

To our knowledge, no comparable audit exists for wheat.

**Contributions.**
1. A file-level audit of nine public wheat disease datasets: duplication, cross-source containment, leakage in the published splits, label conflicts, and licences. Every decision is recorded in a released ledger.
2. A sensitivity analysis and visual validation of the near-duplicate detector, with the conservative figure reported as primary.
3. A leakage-controlled benchmark whose external test comes from an independent source.
4. A controlled comparison from 2.5 M to 304 M parameters, plus direct measurements of inflation and two shortcut probes (§7.1–7.4).
5. A distilled, calibrated small model with a cascade to the expert, exported to ONNX and running offline in the browser and in an Android app (§7.9–7.10).

---

## 2. Related work

**Dataset bias and leakage in plant-disease recognition.** PlantVillage's capture conditions allow background-only classifiers to succeed [7]. Duplicate-aware audits have been published for bananas [10], grapes [9] and a 120-class plant-health collection [8]. Cross-dataset evaluation consistently exposes large generalisation gaps [11]. We extend this line to wheat, across nine sources, and add an analysis of the published splits and of licences.

**Wheat disease datasets.** Most public wheat sets are folder-labelled collections on Kaggle. A few are documented field collections: WFD2020 (Russia) [19], YELLOW-RUST-19 (Turkey, with severity levels) [20], and the John Innes Centre set of 19,160 field images from the UK and Ireland [18]. The JIC set reports 97% accuracy on a 60/20/20 split of the same collection; only a 999-image subset, drawn from its test split, is public [18]. WSDD11 [17], released while this work was in progress, independently confirms the duplication problem: merging seven public sources gave 40,844 original images, 18,649 duplicates were removed, and 6,575 images in 11 classes were kept. Its benchmark uses an approximately 50:50 group-aware split with no validation set and no external source, and its authors state that "each hyper-parameter is selected by test accuracy", which they note "may yield slightly optimistic estimates" [17]; the best reported result is 85.35% accuracy (macro-F1 84.51). Our work differs in three ways: we keep a separate validation set, we test on sources never used for training, and we publish per-source containment numbers.

**Foundation models for agriculture.** Self-supervised vision transformers such as DINOv2 [12] provide strong frozen features. Mobile architectures such as MobileNetV4 [13] target on-device inference. Knowledge distillation [14] transfers a large model's behaviour to a small one. Temperature scaling [15] improves the reliability of confidence scores, which matters when a model should say "retake the photo" instead of guessing.

**Dataset documentation.** Croissant [16] provides machine-readable dataset metadata. We release our benchmark index in that format.

---

## 3. Data collection and audit

### 3.1 Sources

| id | dataset (Kaggle) | licence | files |
|---|---|---|---|
| S0 | team data-preparation notebook | derived from public sources | 7,766 |
| S1 | kushagra3204/wheat-plant-diseases | CC0-1.0 | 14,154 |
| S2 | freedomfighter1290/wheat-disease | MIT | 21,212 |
| S3 | buffyhridoy/wheat-disease | unknown | 2,942 |
| S4 | shadabhussain/cgiar-computer-vision-for-crop-disease | unknown | 1,485 |
| S5 | olyadgetch/wheat-leaf-dataset | copyright-authors | 407 |
| S6 | yasserhessein/wheat-disease-dataset-small | other | 999 |
| S8 | jocelyndumlao/wheat-nitrogen-deficiency-and-leaf-rust-image | CC0-1.0 | 859 |
| S10 | sabaunnisa/wheat-rust-disease | other | 1,331 |
| | **total** | | **51,155** |

Licences were read from the Kaggle API metadata on 2026-12-22.

### 3.2 Per-image processing

Each file was decoded, and corrupt or very small files were rejected. For every image we recorded:
- EXIF and size.
- Brightness, contrast, green-pixel fraction, and sharpness (Laplacian variance).
- SHA-1 of the file and of the decoded pixels.
- A 64-bit difference hash (dHash) computed on a 9×8 grayscale thumbnail.

Images were re-encoded to a standard JPEG (longest side 768 px).

Folder names were mapped to canonical labels through a synonym table. For example, "stripe rust", "yellow rust" and "rust yellow" all map to `yellow_rust`. Unmapped folders (insects, root diseases) were held out.

### 3.3 Duplicate clustering

Images were linked when their decoded pixels were identical or their dHash Hamming distance was at most a threshold *d*. Linked images were grouped into clusters with union-find. A cluster whose members carried different mapped labels was marked a **label conflict**.

The pipeline used *d* ≤ 6 to build the benchmark, which deliberately errs towards removing data. All headline numbers in this paper use **d = 0**, i.e. identical or re-encoded copies only.

### 3.4 Validation of the detector

We drew sample pairs at each distance band and inspected them (Fig. A1):
- **At d = 5–6:** 8 of 10 sampled *cross-source* pairs were different images. Plain black backgrounds make unrelated leaves hash alike, and one chained cluster grew to 990 images, 839 of them from S8.
- **At d = 7–10:** some true copies were missed.

dHash is therefore neither a precise nor a complete detector at loose thresholds. This motivates reporting d = 0 as the primary, conservative figure, and the sensitivity table below.

---

## 4. Audit results

### 4.1 Duplication

| threshold | unique clusters | duplicates | random-split leakage | S1 published test | S2 published val | S4 published test |
|---|---|---|---|---|---|---|
| **d = 0** | **16,682** | **66.8%** | **86.8%** | **77.5%** | **49.6%** | **37.0%** |
| d ≤ 4 | 14,832 | 70.5% | 89.1% | 87.1% | 55.6% | 38.7% |
| d ≤ 6 | 14,607 | 70.9% | 89.3% | 87.1% | 56.3% | 39.2% |

*Readable images: 50,221. "Random-split leakage" is the share of test images whose cluster also appears in train, averaged over five seeds (s.d. < 0.6). "Published" uses each source's own train/val/test folders.*

The conclusions do not depend on the threshold. Two thirds of the public images are copies, and a random split evaluates mostly on images the model has already seen.

<!-- FIG:overlap | **Figure 1.** Share of each source's images that have an identical or re-encoded copy in another source (d = 0). -->

### 4.2 Containment between sources

Share of each source's readable images that have a copy in another dataset (d = 0):

| S0 | S1 | S2 | S3 | S4 | S5 | S6 | S8 | S10 |
|---|---|---|---|---|---|---|---|---|
| 96.2% | 94.2% | 95.4% | 100% | 94.4% | 100% | 94.1% | 7.0% | 3.4% |

- S3 (2,702 unique images) is entirely contained in S2.
- 962 of S4's 1,038 unique images (the CGIAR collection) also occur in S2.
- S5 and S6 are fully or almost fully contained in S1 and S2.
- Only **S10** and S8 are largely independent.

We therefore use S10 as the external test set. Results reported on S4 as "an external dataset" would be partly in-distribution.

### 4.3 Label conflicts

At d = 0, 532 clusters (3,208 images) carry two or more different labels across or within sources. All of them were excluded from the benchmark.

### 4.4 Licences

Only S1 (CC0), S2 (MIT) and S8 (CC0) clearly permit redistribution. The others are unknown, author-copyright or "other". We do not republish the image sets; we release a hash-and-path index of every file, so the benchmark can be rebuilt from the original sources.

---

## 5. A leakage-controlled benchmark

- One representative per cluster (d ≤ 6, conservative removal).
- Conflicts and unmapped labels removed.
- Classes with at least 300 images kept: blast, fusarium head blight, healthy, leaf rust, powdery mildew, septoria, stem rust, tan spot, yellow rust. Loose smut (228) was dropped.
- Split 70/15/15, stratified by class × source.
- External test: all of S10 (1,142 images; healthy, leaf rust, stem rust, yellow rust).

| class | train | val | test | external (S10) |
|---|---|---|---|---|
| blast | 333 | 72 | 72 | – |
| fusarium head blight | 456 | 98 | 98 | – |
| healthy | 1,635 | 352 | 352 | 224 |
| leaf rust | 1,327 | 285 | 285 | 322 |
| powdery mildew | 508 | 109 | 109 | – |
| septoria | 323 | 70 | 70 | – |
| stem rust | 439 | 94 | 94 | 308 |
| tan spot | 357 | 76 | 76 | – |
| yellow rust | 1,543 | 332 | 332 | 288 |
| **total** | **6,921** | **1,488** | **1,488** | **1,142** |

A residual-leakage check with frozen DINOv2-L and SigLIP2 embeddings (nearest training neighbour of every test image) is reported in §7.8.

---

## 6. Experimental setup

All models were trained in one Kaggle session (2× NVIDIA T4, 10.5 h budget) by a self-contained script with a global deadline. Training settings:
- Mixed precision, AdamW, layer-wise learning-rate decay for ViTs, cosine schedule with warm-up.
- Label smoothing 0.1, square-root class weights, early stopping on validation macro-F1.
- Temperature scaling fitted on validation.

We report macro-F1 with 95% bootstrap intervals (1,000 resamples), ECE before and after scaling, McNemar tests for paired comparisons, latency, and robustness to five synthetic phone degradations: blur, JPEG q = 15, darkening, 64-px down-sampling, and Gaussian noise.

| id | experiment | question |
|---|---|---|
| E01 | EfficientNetV2-S, fine-tuned (21 M) | mid-size CNN |
| E05 | DINOv2 ViT-B/14, fine-tuned (86 M) | mid-size ViT |
| E06 | DINOv2 ViT-L/14, fine-tuned (304 M) | expert / teacher |
| E02–E04 | linear probes: SigLIP2, BioCLIP 2, DINOv2-L | general vs biology-specific features; probe vs fine-tune |
| E08 / E10 | MobileNetV4-M / -S, no distillation | small-model baselines |
| E07 / E09 | MobileNetV4-M / -S distilled from E06 | Sanabel-Lite |
| E11 | E01 on a naive random split of all downloaded images | **inflation** |
| E12 / E13 | predict the *source* (all classes / healthy only) | **source fingerprint** |
| E14 | train on a 16-px image border only | **background shortcut** |
| E15–E17 | 10 / 25 / 50% of training data | **data efficiency** |
| E18 | trained on the team's 3-class data (S0) only | team baseline |

---

## 7. Results

All numbers are macro-F1 with 95% bootstrap intervals (1,000 resamples). They come from `results/posthoc/results_ci.csv` (run `J0009_posthoc`), and paired comparisons are exact McNemar tests (`mcnemar.csv`). All 18 experiments completed in one 3 h 00 min Kaggle session.

### 7.1 Model size (RQ1)

<!-- FIG:size | **Figure 3.** Internal and unseen-source (S10) macro-F1 by model size. KD = distilled from DINOv2-L. -->

| exp | model | params | internal test | unseen source (S10) |
|---|---|---|---|---|
| E10 | MobileNetV4-S | 2.5 M | 0.799 [0.773–0.822] | 0.703 [0.677–0.728] |
| E09 | MobileNetV4-S, distilled | 2.5 M | 0.807 [0.781–0.829] | 0.763 [0.739–0.785] |
| E08 | MobileNetV4-M | 8.5 M | 0.853 [0.830–0.872] | 0.755 [0.733–0.778] |
| E07 | MobileNetV4-M, distilled | 8.5 M | 0.827 [0.802–0.848] | 0.777 [0.756–0.798] |
| E01 | EfficientNetV2-S | 20.2 M | 0.902 [0.883–0.918] | 0.853 [0.834–0.871] |
| E05 | DINOv2 ViT-B/14 | 85.7 M | **0.909** [0.890–0.926] | 0.877 [0.859–0.893] |
| E06 | DINOv2 ViT-L/14 | 303.2 M | 0.904 [0.885–0.919] | **0.921** [0.907–0.935] |

**On the internal test, accuracy saturates at about 20 M parameters.** E06 and E01 disagree on 108 images, split 58/50 (p = 0.50), and E06 against E05 gives p = 0.49.

**On the unseen source, size keeps helping:**
- E06 beats E01 on 131 images and loses on 44 (p < 10⁻⁶).
- E06 also beats E05 (p = 2·10⁻⁶).

Phone-size models (2.5–8.5 M) lose 5–10 points internally and 8–22 points on the unseen source.

### 7.2 Distillation and cascade

Distillation from E06 did not change internal accuracy significantly:
- E07 vs E08: p = 0.18.
- E09 vs E10: p = 1.0.

It did improve accuracy on the unseen source:
- +2.2 points for MobileNetV4-M (p = 0.016).
- +6.0 points for MobileNetV4-S (p = 4·10⁻⁵).

With distillation, the 2.5 M student matches the undistilled 8.5 M model on S10.

In the cascade, E07 answers first and defers to E06 when its calibrated confidence is below τ:
- At τ = 0.80, 16.5% of internal images reach the expert and macro-F1 rises from 0.827 to 0.881, about 75% of the gap to the expert.
- On S10 the student defers more often (36% at τ = 0.80), which is the desired behaviour on unfamiliar data, and the cascade reaches 0.884. At τ = 0.85 it reaches 0.897 with 43% deferred.

### 7.3 Inflation from a naive split

<!-- FIG:inflation | **Figure 2.** The same model trained on a naive random split and on the leakage-controlled split, scored on its own test split and on the unseen source S10. -->

| | reported (same-split test) | unseen source (S10) | gap |
|---|---|---|---|
| E11: EfficientNetV2-S, naive random split | **0.939** [0.932–0.946] | **0.734** [0.709–0.759] | 20.5 pts |
| E01: same model, clean split | 0.902 [0.883–0.918] | 0.853 [0.834–0.871] | 4.9 pts |

The naive split does more than inflate the reported score: it selects a model that is significantly worse on new data. E01 is right and E11 wrong on 200 S10 images, against 63 the other way round (p < 10⁻⁶).

### 7.4 Border-only and source-identification probes

**E14, border only.** A model trained and tested on only the outer 16-px frame of each 224-px image (26.5% of the pixels, centre masked) reaches 0.800 internal macro-F1 (majority baseline 0.04) and 0.545 on S10. In close-up photographs the frame still contains diseased tissue, so this shows that the image centre is not needed. It is not a pure background shortcut, and a leaf-segmentation mask is needed for that test.

**E12 and E13, source identification.** These did **not** give clean evidence of a source fingerprint:
- E12 predicts S0/S1/S2 with 0.899 accuracy (majority 0.646). In this benchmark, however, source is confounded with class: blast and tan spot come only from S1, and leaf rust only from S0.
- Within healthy images (E13), accuracy, 0.963, is *below* the majority baseline of 0.980. The minority source has only 7 test images.

We therefore make no fingerprint claim.

### 7.5 Data efficiency

| training images | internal | S10 |
|---|---|---|
| 696 (10%) | 0.673 | 0.474 |
| 1,733 (25%) | 0.798 | 0.575 |
| 3,464 (50%) | 0.860 | 0.777 |
| 6,921 (100%) | 0.902 | 0.853 |

The curve has not saturated, especially on the unseen source. More independent images, from more fields, are likely to help more than a larger model.

### 7.6 Robustness to phone-like degradations (internal macro-F1)

| exp | clean | blur | JPEG q15 | dark | 64 px | noise |
|---|---|---|---|---|---|---|
| E06 | 0.904 | 0.868 | 0.855 | 0.903 | 0.804 | 0.866 |
| E05 | 0.909 | 0.830 | 0.837 | 0.900 | 0.728 | 0.833 |
| E01 | 0.902 | 0.668 | 0.822 | 0.867 | 0.604 | 0.741 |
| E07 | 0.827 | 0.623 | 0.771 | 0.791 | 0.558 | 0.593 |
| E08 | 0.853 | 0.602 | 0.795 | 0.823 | 0.486 | 0.542 |

The large self-supervised expert is markedly more robust, and small models collapse under low resolution and noise. §7.9 shows how this is fixed.

### 7.7 Frozen features and the team baseline

**Frozen features.** Among linear probes, BioCLIP 2 transfers best to S10: 0.780, against 0.550 for SigLIP2 and 0.620 for DINOv2-L. Fine-tuning DINOv2-L raises S10 accuracy from 0.620 to 0.921.

**Team baseline.** On the three classes it covers, a model trained only on the team's original data (E18) matches the model trained on the merged benchmark:

| | internal (n = 969) | S10 (n = 834) |
|---|---|---|
| E18, team data only | 0.963 | 0.945 |
| E01, merged benchmark | 0.959 | 0.939 |

Merging therefore adds six diseases at no cost on the original three.

### 7.8 Residual leakage

For every test image we computed the cosine similarity of its frozen DINOv2-L embedding to the nearest training image:
- 10.0% of internal test images have a neighbour above 0.95, and 1.0% above 0.98.
- On S10 the figure is 1.2% above 0.95.

Inspection of the most similar pairs (Fig. A2) shows crops, rotations and re-photographs that dHash cannot detect. S10 contains rotated copies of some training images.

Removing these images changes the scores as follows:

| exp | internal, all | internal, cos ≤ 0.95 (n = 1,339) | S10, all | S10, cos ≤ 0.95 (n = 1,128) |
|---|---|---|---|---|
| E06 | 0.904 | 0.895 | 0.921 | 0.920 |
| E05 | 0.909 | 0.898 | 0.877 | 0.876 |
| E01 | 0.902 | 0.887 | 0.853 | 0.851 |
| E07 | 0.827 | 0.808 | 0.777 | 0.777 |

*(Source: `residual_leakage_effect_E04.csv`.)*

Internal scores carry about 1–2 points of residual optimism, and external scores are unaffected. No conclusion changes.

### 7.9 Robust distillation (batch 2)

The students were trained with random phone-like degradations applied to half of the training images:
- Gaussian blur σ 0.5–2.5.
- JPEG quality 10–60.
- Brightness 0.35–0.9.
- Down-sampling to 48–160 px.
- Gaussian noise σ 0.02–0.10.

The frozen E06 teacher sees the same degraded image. Two degradations were **held out** from training and used only for evaluation: 9-px horizontal motion blur, and contrast reduced to 0.4. The teacher weights were loaded from the batch-1 output, so E06 was not retrained.

| exp | student | params | ONNX | internal | S10 |
|---|---|---|---|---|---|
| E19 | MobileNetV4-M | 8.5 M | 34 MB | 0.844 [0.822–0.866] | 0.767 [0.742–0.790] |
| E20 | MobileNetV4-M, no KD | 8.5 M | 34 MB | 0.818 [0.795–0.839] | 0.745 [0.721–0.768] |
| E24 | MobileNetV4-M, 40 epochs | 8.5 M | 34 MB | 0.836 [0.813–0.860] | 0.823 [0.803–0.843] |
| E21 | MobileNetV4-S | 2.5 M | 10 MB | 0.817 [0.792–0.838] | 0.769 [0.746–0.790] |
| **E22** | **EfficientNet-B0** | **4.0 M** | **16 MB** | **0.873** [0.852–0.892] | **0.823** [0.802–0.842] |
| E23 | EfficientNetV2-S | 20.2 M | 81 MB | 0.878 [0.857–0.897] | 0.866 [0.848–0.883] |

Robustness, as internal macro-F1 (*motion* and *low contrast* were never used in training):

| exp | clean | blur | JPEG q15 | dark | 64 px | noise | *motion* | *low contrast* |
|---|---|---|---|---|---|---|---|---|
| E07 (batch 1) | 0.827 | 0.623 | 0.771 | 0.791 | 0.558 | 0.593 | – | – |
| E19 | 0.844 | 0.800 | 0.811 | 0.823 | 0.797 | 0.817 | 0.803 | 0.798 |
| E22 | 0.873 | 0.821 | 0.830 | 0.862 | 0.804 | 0.838 | 0.819 | 0.852 |
| E06 (expert) | 0.904 | 0.868 | 0.855 | 0.903 | 0.804 | 0.866 | – | – |

**Findings:**
1. **Robustness at no cost.** Robust distillation raises low-resolution F1 from 0.558 to 0.797 and noise F1 from 0.593 to 0.817. Clean accuracy is unchanged: E19 vs E07 gives p = 0.58 internal and p = 1.0 on S10. The gains extend to both held-out degradations.
2. **Distillation is what makes the degradations useful.** With the same degradations, the distilled E19 beats E20, trained without distillation, by 2.6 points internally (p = 6·10⁻⁴) and by 2.2 points on S10 (p = 0.019).
3. **Training length matters for generalisation.** With 40 epochs instead of 25, S10 F1 rises from 0.767 to 0.823 (p = 4·10⁻⁴). Internal F1 does not change.
4. **Architecture matters at this size.** EfficientNet-B0, with 4.0 M parameters, beats MobileNetV4-M, with 8.5 M, on both tests (p < 10⁻⁴).

E22 remains 2.9 points below EfficientNetV2-S internally and 3.0 points below on S10 (p = 0.005 for both). It is, however, far more robust: 0.804 against 0.604 at 64 px, and 0.821 against 0.668 under blur.

A cascade from E22 to E06 performs as follows:
- Deferring 16.9% of internal images reaches 0.898, against 0.904 for the expert alone.
- Deferring 33% of S10 images reaches 0.905.

At 90% coverage, E22's accuracy is 0.937.

### 7.10 Nine more sources and three held-out countries (batch 3)

**Protocol (pre-registered, D-036).** Nine new public sources (S11–S19) went through the same audit. The original benchmark was kept unchanged. New images were admitted only if their near-duplicate cluster contained no image of any earlier source. Four sources were held out as *ext2* before any result: S11 (WFD2020, Russia [19]), S12 (YELLOW-RUST-19, Turkey [20], with severity levels), S16 (JIC subset, UK [18]) and S19 (Bangladesh). The other five formed a training pool. In one Kaggle session, 13 earlier models were re-evaluated from their weights, with their own temperature; internal scores reproduced exactly (Δ = 0 for all 13) and S10 scores within 0.001. The same recipes were then retrained on the expanded data (train 6,921 → 12,503).

<!-- FIG:containment | **Figure 4.** Share of each new source (S11–S19) already present, as exact file or pixel copies, in earlier sources. -->

**Containment.** Exact file or pixel copies of earlier sources:

| Source | Images | Copies of earlier sources |
|---|---|---|
| S11 WFD2020 (Russia) | 2,578 | 2,410 (93.5%) |
| S16 JIC public subset (UK) | 999 | 999 (100%) |
| S13, S15 (Kaggle) | 3,364; 4,562 | 100%; 100% |
| S14, S18 | 2,270; 2,236 | 18.9%; 12.6% |
| S12 YELLOW-RUST-19 (Turkey) | 5,421 | 9.6% (no exact copies) |
| S17 WDID (China) | 8,000 | 1.0% |
| S19 Bangladesh | 1,603 | 0% |

ext2 thus holds 4,747 images from Turkey (159 healthy, 4,588 yellow rust), 426 from Bangladesh (181 blast, 245 healthy) and 161 from Russia; S16 contributes none. Only 1.4% of ext2 images have a DINOv2-L cosine above 0.95 to any training image, and removing them changes F1 by less than 0.01. We do not interpret the Russian residue (157 powdery mildew, 4 leaf rust): it is small, dominated by one class, and not a random sample of WFD2020.

**Earlier models on unseen countries** (macro-F1 over the classes present; majority baseline in the last row):

| Model | Turkey | Bangladesh |
|---|---|---|
| DINOv2-L expert (E06) | 0.642 [0.619–0.662] | 0.809 [0.772–0.846] |
| DINOv2-B (E05) | 0.637 | 0.860 [0.825–0.892] |
| EfficientNetV2-S (E01) | 0.561 | 0.804 |
| EfficientNet-B0 student (E22) | 0.629 | 0.804 |
| MobileNetV4-S (E10) | 0.639 | 0.660 |
| Majority class | 0.492 (accuracy 0.967) | 0.365 |

On Turkey, accuracy (0.79–0.88) is below the trivial "always rust" baseline, for the reason shown in the severity table below.

<!-- FIG:expansion | **Figure 5.** Same recipes before (v1) and after (v2) the data expansion, on the two held-out countries. -->

**Does more data help?** Same recipe, same images, McNemar:

| Comparison | Internal | S10 | Turkey | Bangladesh |
|---|---|---|---|---|
| Expert v2 (E26) vs E06 | 0.904 vs 0.904 (p = 1.0) | 0.923 vs 0.921 (p = 0.66) | **0.709 vs 0.642 (p < 10⁻⁶)** | **0.885 vs 0.809 (p = 3·10⁻⁶)** |
| Student, KD from E26 (E28) vs E22 | 0.876 vs 0.873 (p = 0.69) | 0.836 vs 0.823 (p = 0.14) | **0.655 vs 0.629 (p < 10⁻⁶)** | 0.839 vs 0.804 (p = 0.22) |
| Student, KD from E06 (E25) vs E22 | 0.884 vs 0.873 (p = 0.30) | 0.823 vs 0.823 (p = 0.51) | 0.630 vs 0.629 (p = 0.66) | 0.805 vs 0.804 (p = 0.44) |
| EfficientNetV2-S v2 (E27) vs E01 | 0.892 vs 0.902 (p = 0.63) | **0.817 vs 0.853 (p = 0.002)** | **0.674 vs 0.561 (p < 10⁻⁶)** | 0.788 vs 0.804 (p = 0.11) |

1. More diverse data improves the expert on both unseen countries with no loss elsewhere.
2. For the 4 M student, data alone changes nothing (E25); the gain arrives through the teacher (E28 vs E25: p < 10⁻⁶ on Turkey, p = 0.008 on Bangladesh).
3. Not every model benefits: EfficientNetV2-S gains 11 points on Turkey but loses 3.6 on S10.
4. A test split drawn from the new pool sources reaches 0.96–0.97, but 49% of its images have a near-copy (cosine > 0.95) in training. We report it only as a warning.

<!-- FIG:severity | **Figure 6.** Yellow-rust recall of the expert by severity level, Turkish field photos (S12), before and after the data expansion. -->

**Severity.** Yellow-rust recall by severity level on Turkey (0 = healthy, specificity):

| Model | 0 | R | MR | MRMS | MS | S |
|---|---|---|---|---|---|---|
| E06 expert | 0.987 | 0.264 | 0.455 | 0.966 | 1.000 | 0.999 |
| E26 expert v2 | 0.843 | 0.606 | 0.697 | 0.998 | 1.000 | 1.000 |
| E22 student | 0.994 | 0.302 | 0.387 | 0.936 | 1.000 | 1.000 |
| E28 student v2 | 0.956 | 0.420 | 0.485 | 0.966 | 1.000 | 1.000 |

All models detect moderate and severe infection almost perfectly and miss most mild, early infection. The expanded data roughly doubles early detection for the expert, at the cost of more false alarms on healthy leaves (specificity 0.987 → 0.843). E28 replaces E22 as the released student: it is not significantly worse on any test and is significantly better on Turkey.

---

## 8. Discussion

**RQ1.** We pre-registered three readings before training, and the results match the second:
- Accuracy on images like the training data saturates at a mid size, about 20 M parameters.
- Generalisation to a new source keeps improving with scale.

After batch 2, a 4 M-parameter, 16 MB student is within about 3 points of the saturation point and as robust as the expert at low resolution. The original hypothesis, that a phone-size model loses nothing, therefore holds only partly:
- Saturation is real, but it occurs at 20 M rather than 2.5–8.5 M parameters.
- On new sources, size matters.
- Robust distillation closes most of the gap; the cascade closes the rest.

**RQ on data access (batch 3).** More public data helped less than its file count suggests, because much of it was already in our pool under other names. The part that was genuinely new improved the expert on two unseen countries, and it reached the phone-size model only through distillation. The limit that remains is not size but early infection, which is exactly when a warning is most useful.

**What this means for the product.** Three findings make a small model usable in practice:
- Distillation transfers part of the expert's generalisation to the student.
- Calibrated confidence lets the student know when to defer.
- The cascade recovers most of the gap at a fraction of the expert's cost.

**For the field.** A random split promised 0.94 and delivered 0.73. Moreover, model selection on a leaky split prefers the model that generalises worse. Leakage control is not a detail of evaluation; it changes which model is chosen.

---

## 9. Limitations

- All images come from datasets published online, and none were collected in Egyptian fields. S10 is the most independent source available, not a field trial.
- dHash at loose thresholds produces both false matches (plain backgrounds) and misses. We report d = 0 as primary, with the sensitivity table.
- Several classes come from a single source, so source and class are partly confounded. E12/E13 quantify this.
- Severity estimation and economic estimates are proof-of-concept.
- ext2 is dominated by yellow rust from one Turkish collection; the Bangladesh set covers only blast and healthy leaves, and the Russian residue is too small to interpret.
- Transitive dHash clustering produced one cluster of 1,254 images; it affects the containment estimate for S14 slightly, but not the exact-copy figures.
- Mild infections (severity R and MR) are mostly missed; the demo states this limit.
- False alarms in a new setting: on healthy leaves from Bangladesh, the released student (E28) predicts a disease for 76 of 245 images (31%), 46 of them as blast and 33 with confidence above 0.9. Calibration on the internal data does not transfer to a new country.
- Some public images carry burned-in text from earlier models (for example a predicted label printed on the photo), a further data-quality problem that a duplicate audit does not catch.

---

## Code and data availability

Code, the per-image audit ledger, the benchmark split index, the released model and the Android app are at https://github.com/KSABBAS/sanabel. A notebook that recomputes the duplication and leakage figures from the original public datasets is at https://www.kaggle.com/code/ksabbas/sanabel-wheat-disease-duplicate-audit.

## References

1. UkrAgroConsult (2026). Egypt's wheat imports fell by 8% in 2025. https://ukragroconsult.com/en/news/egypts-wheat-imports-fell-by-8-in-2025/
2. Ahram Online, citing FAO. https://english.ahram.org.eg/News/575108.aspx
3. CSIRO. Wheat rust. https://csiro.au/en/research/plants/pathogens-pests-weeds/rusts-and-mildews/wheat-rust
4. CIMMYT. https://www.cimmyt.org/?p=30116
5. Stripe-rust yield losses in Gharbia, Egypt (EKB). https://journals.ekb.eg/article_234551.html
6. Cultivar losses and the severity–loss relation (EKB). https://journals.ekb.eg/article_92381.html
7. Noyan, M. (2022). Uncovering bias in the PlantVillage dataset. arXiv:2206.04374.
8. CropCop (2026). arXiv:2608.25539.
9. Dataset-centric benchmark for grape leaf disease (2026). arXiv:2608.20608.
10. Banana nutrient-deficiency leakage audit. Research Square rs-11860184.
11. Cross-dataset generalisation of plant-disease models. Research Square rs-11242039.
12. Oquab, M. et al. (2023). DINOv2. arXiv:2304.07193.
13. Qin, D. et al. (2024). MobileNetV4. arXiv:2404.10518.
14. Hinton, G., Vinyals, O., Dean, J. (2015). Distilling the knowledge in a neural network. arXiv:1503.02531.
15. Guo, C. et al. (2017). On calibration of modern neural networks. arXiv:1706.04599.
16. Akhtar, M. et al. (2024). Croissant. arXiv:2403.19546.
17. Zhang, Y., Wang, S., Li, H., Zhang, H., Zhang, D., Abd-Elsalam, K. A. (2026). WSDD11: A Comprehensive Benchmark Dataset and Baseline for Wheat Disease Recognition. arXiv:2612.05085.
18. Long, M., Hartley, M., Morris, R. J., Brown, J. K. M. (2023). Classification of wheat diseases using deep learning networks with field and glasshouse images. Plant Pathology 72(3), 536–547. doi:10.1111/ppa.13684. Subset: Zenodo 7573133 (CC BY 4.0).
19. Genaev, M. A. et al. (2021). Image-based wheat fungi diseases identification by deep learning. Plants 10(8), 1500 (WFD2020).
20. Hayit, T., Erbay, H., Varçın, F., Hayit, F., Akci, N. (2021). Determination of the severity level of yellow rust disease in wheat by using convolutional neural networks. Journal of Plant Pathology 103(3), 923–934 (YELLOW-RUST-19).

---

## Appendix: all experiments

Every training experiment, as recorded in the result files. Internal = leakage-controlled test split (E11 uses its own random split); S10 = the unseen source; Turkey and Bangladesh = sources held out of the v2 data. All values are macro-F1. E29 is the embedding-similarity check for residual leakage (§7.10), not a model.

| exp | experiment | params (M) | internal | S10 | Turkey | Bangladesh | note |
|---|---|---|---|---|---|---|---|
| E01 | EfficientNetV2-S | 20.2 | 0.902 | 0.853 | 0.561 | 0.804 |  |
| E02 | SigLIP2, linear probe | 92.9 | 0.855 | 0.550 | – | – |  |
| E03 | BioCLIP 2, linear probe | 304.0 | 0.849 | 0.780 | – | – |  |
| E04 | DINOv2-L, linear probe | 303.2 | 0.852 | 0.620 | – | – |  |
| E05 | DINOv2-B | 85.7 | 0.909 | 0.877 | 0.637 | 0.860 |  |
| E06 | DINOv2-L (expert) | 303.2 | 0.904 | 0.921 | 0.642 | 0.809 |  |
| E07 | MobileNetV4-M + KD | 8.4 | 0.827 | 0.777 | 0.594 | 0.781 |  |
| E08 | MobileNetV4-M | 8.4 | 0.853 | 0.755 | 0.617 | 0.663 |  |
| E09 | MobileNetV4-S + KD | 2.5 | 0.807 | 0.762 | 0.606 | 0.668 |  |
| E10 | MobileNetV4-S | 2.5 | 0.799 | 0.703 | 0.639 | 0.659 |  |
| E11 | EfficientNetV2-S, random split | 20.2 | 0.939 | 0.734 | – | – | different test set (random split) |
| E12 | source identification, all classes | 20.2 | 0.798 | – | – | – | predicts the source, not the disease |
| E13 | source identification, healthy only | 20.2 | 0.730 | – | – | – | predicts the source, not the disease |
| E14 | 16-px image border only | 20.2 | 0.799 | 0.545 | – | – |  |
| E15 | EfficientNetV2-S, 10% of data | 20.2 | 0.672 | 0.474 | – | – |  |
| E16 | EfficientNetV2-S, 25% of data | 20.2 | 0.798 | 0.575 | – | – |  |
| E17 | EfficientNetV2-S, 50% of data | 20.2 | 0.860 | 0.777 | – | – |  |
| E18 | team 3-class data only | 20.2 | 0.963 | 0.945 | – | – | 3 classes only |
| E19 | MobileNetV4-M + robust KD | 8.4 | 0.844 | 0.767 | 0.599 | 0.824 |  |
| E20 | MobileNetV4-M, robust, no KD | 8.4 | 0.818 | 0.745 | 0.546 | 0.702 |  |
| E21 | MobileNetV4-S + robust KD | 2.5 | 0.817 | 0.769 | 0.640 | 0.748 |  |
| E22 | EfficientNet-B0 + robust KD | 4.0 | 0.873 | 0.823 | 0.629 | 0.804 |  |
| E23 | EfficientNetV2-S + robust KD | 20.2 | 0.878 | 0.866 | 0.604 | 0.848 |  |
| E24 | MobileNetV4-M + robust KD, 40 epochs | 8.4 | 0.836 | 0.823 | 0.616 | 0.790 |  |
| E25 | EfficientNet-B0, v2 data, KD from E06 | 4.0 | 0.884 | 0.823 | 0.630 | 0.805 |  |
| E26 | DINOv2-L, v2 data (expert) | 303.2 | 0.904 | 0.923 | 0.709 | 0.885 |  |
| E27 | EfficientNetV2-S, v2 data | 20.2 | 0.892 | 0.817 | 0.674 | 0.788 |  |
| E28 | EfficientNet-B0, v2 data, KD from E26 (released) | 4.0 | 0.876 | 0.836 | 0.655 | 0.839 |  |

Recall per class for the released model (E28) and its teacher (E26); image counts in brackets.

| class | E28 internal | E26 internal | E28 S10 | E26 S10 |
|---|---|---|---|---|
| blast | 0.83 (72) | 0.90 (72) | – | – |
| fusarium head blight | 0.86 (98) | 0.89 (98) | – | – |
| healthy | 0.89 (352) | 0.92 (352) | 0.95 (224) | 0.98 (224) |
| leaf rust | 0.92 (285) | 0.91 (285) | 0.97 (322) | 0.96 (322) |
| powdery mildew | 0.94 (109) | 0.96 (109) | – | – |
| septoria | 0.89 (70) | 0.93 (70) | – | – |
| stem rust | 0.90 (94) | 0.95 (94) | 0.49 (308) | 0.81 (308) |
| tan spot | 0.76 (76) | 0.75 (76) | – | – |
| yellow rust | 0.96 (332) | 0.98 (332) | 0.85 (288) | 0.90 (288) |

## Appendix: reproducibility

| item | file |
|---|---|
| per-image ledger | `data/work/ledger.csv.gz` |
| near-duplicate pairs | `data/work/dedup/pairs.csv` |
| sensitivity table | `results/analysis/dedup_sensitivity.json` |
| visual pair samples (Fig. A1) | `results/analysis/pairs_*.png` |
| benchmark split | `data/packages/sanabel-clean/splits.csv` |
| model results, CIs, McNemar, cascade, corruptions | `results/posthoc/` (run `J0009_posthoc`) |
| residual-leakage effect | `results/posthoc/residual_leakage_effect_E04.csv` |
| batch 2 (robust distillation) | Kaggle `ksabbas/sanabel-train-b2`; `results/posthoc_b2/` (run `J0012_posthoc_20261222-114251`) |
| training batch | Kaggle kernel `ksabbas/sanabel-train-b1`; configuration in `results/_batches/sanabel-train-b1.json` |
