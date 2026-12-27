import json
CONFIG = json.loads(r'''{"experiments": [{"id": "X06", "kind": "evaluate", "weights_exp": "E06", "bs": 64, "gpu": 0}, {"id": "X05", "kind": "evaluate", "weights_exp": "E05", "bs": 64, "gpu": 0}, {"id": "X01", "kind": "evaluate", "weights_exp": "E01", "bs": 64, "gpu": 0}, {"id": "X23", "kind": "evaluate", "weights_exp": "E23", "bs": 64, "gpu": 0}, {"id": "X08", "kind": "evaluate", "weights_exp": "E08", "bs": 64, "gpu": 0}, {"id": "X10", "kind": "evaluate", "weights_exp": "E10", "bs": 64, "gpu": 0}, {"id": "X20", "kind": "evaluate", "weights_exp": "E20", "bs": 64, "gpu": 0}, {"id": "E26", "kind": "finetune", "model": "vit_large_patch14_dinov2.lvd142m", "img": 224, "epochs": 10, "bs": 32, "accum": 2, "lr": 6e-05, "layer_decay": 0.85, "wd": 0.05, "drop_path": 0.2, "grad_ckpt": true, "patience": 4, "eval_corruptions": true, "gpu": 0}, {"id": "E28", "kind": "distill", "model": "efficientnet_b0.ra_in1k", "img": 224, "bs": 64, "wd": 0.05, "export_onnx": true, "eval_corruptions": true, "train_phone": 0.5, "lr": 0.0005, "epochs": 25, "patience": 6, "teacher_model": "vit_large_patch14_dinov2.lvd142m", "teacher_img": 224, "kd_T": 4.0, "kd_alpha": 0.7, "teacher_exp": "E26", "gpu": 0}, {"id": "X07", "kind": "evaluate", "weights_exp": "E07", "bs": 64, "gpu": 1}, {"id": "X09", "kind": "evaluate", "weights_exp": "E09", "bs": 64, "gpu": 1}, {"id": "X19", "kind": "evaluate", "weights_exp": "E19", "bs": 64, "gpu": 1}, {"id": "X21", "kind": "evaluate", "weights_exp": "E21", "bs": 64, "gpu": 1}, {"id": "X22", "kind": "evaluate", "weights_exp": "E22", "bs": 64, "gpu": 1}, {"id": "X24", "kind": "evaluate", "weights_exp": "E24", "bs": 64, "gpu": 1}, {"id": "E25", "kind": "distill", "model": "efficientnet_b0.ra_in1k", "img": 224, "bs": 64, "wd": 0.05, "export_onnx": true, "eval_corruptions": true, "train_phone": 0.5, "lr": 0.0005, "epochs": 25, "patience": 6, "teacher_model": "vit_large_patch14_dinov2.lvd142m", "teacher_img": 224, "kd_T": 4.0, "kd_alpha": 0.7, "teacher_exp": "E06", "gpu": 1}, {"id": "E27", "kind": "finetune", "model": "tf_efficientnetv2_s.in21k_ft_in1k", "img": 224, "bs": 64, "lr": 0.0003, "wd": 0.05, "patience": 4, "epochs": 15, "eval_corruptions": true, "gpu": 1}, {"id": "E29", "kind": "probe", "backbone": "timm:vit_large_patch14_dinov2.lvd142m", "gpu": 1}], "deadline_h": 9.5, "seed": 42, "dataset": "ksabbas/sanabel-v2", "extra_datasets": [], "run_id": "J0015_train_20261222-145016"}''')

# Sanabel training kernel. Runs on Kaggle (2x T4). The Colab `train` job prepends
#   CONFIG = {...}
# and pushes this file as a private script kernel with the private data package
# attached. Everything is written under /kaggle/working/out and pulled back to Drive.
#
# Design:
#   - orchestrator (main): finds data, extracts images to local disk, starts one
#     worker process per GPU (CUDA_VISIBLE_DEVICES), logs GPU telemetry, writes summary.
#   - worker: runs its experiments one after another; each experiment is isolated
#     (an error is recorded and the next one runs).
#   - kinds: "finetune" (timm model, AMP, layer decay, cosine, early stop) and
#     "probe" (frozen backbone features + logistic regression).
#   - dead-man: a global deadline (CONFIG["deadline_h"]) stops training gracefully
#     so outputs are always saved before Kaggle's 12h limit.
import csv
import glob
import json
import math
import os
import random
import shutil
import subprocess
import sys
import threading
import time
import traceback
import zipfile
from pathlib import Path

try:
    CONFIG  # noqa: F821  (injected)
except NameError:
    CONFIG = json.loads(os.environ.get("SANABEL_CONFIG", "{}"))

OUT = Path(CONFIG.get("out_dir", "/kaggle/working/out"))
OUT.mkdir(parents=True, exist_ok=True)
T0 = float(os.environ.get("SANABEL_T0", time.time()))
DEADLINE = T0 + CONFIG.get("deadline_h", 10.5) * 3600
IMG_DIR = Path(CONFIG.get("img_dir", "/tmp/sanabel_images"))


def log(msg, name="kernel"):
    line = f"[{time.strftime('%H:%M:%S')} +{(time.time() - T0) / 60:6.1f}m] {msg}"
    print(line, flush=True)
    with open(OUT / f"{name}_log.txt", "a", encoding="utf-8") as f:
        f.write(line + "\n")


def save_json(path, obj):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj, indent=1, default=str), encoding="utf-8")
    os.replace(tmp, path)


# =============================================================== data
def find_package(name=None):
    """name = package (Kaggle dataset slug); default = CONFIG['dataset']. Several packages
    can be attached (e.g. sanabel-data + sanabel-naive)."""
    if CONFIG.get("data_dirs", {}).get(name or ""):
        return Path(CONFIG["data_dirs"][name or ""])
    if CONFIG.get("data_dir") and not name:
        return Path(CONFIG["data_dir"])
    c = sorted(glob.glob("/kaggle/input/**/splits.csv", recursive=True))
    if not c:
        raise FileNotFoundError("splits.csv not found under /kaggle/input")
    want = name or CONFIG.get("dataset", "").split("/")[-1]
    hit = [x for x in c if want and want in Path(x).parent.parts]
    if hit:
        return Path(hit[0]).parent
    if name:
        raise FileNotFoundError(f"package {name} not attached (found {c})")
    return Path(c[0]).parent


def prepare_images(pkg: Path, rows, target: Path = None):
    """Images come as images.zip (extracted to local disk) or already extracted."""
    target = target or IMG_DIR
    first = rows[0]["uid"] + ".jpg"
    if (target / first).exists():
        return target
    z = pkg / "images.zip"
    if z.exists():
        target.mkdir(parents=True, exist_ok=True)
        t = time.time()
        with zipfile.ZipFile(z) as zf:
            zf.extractall(target)
        log(f"extracted images.zip ({z.stat().st_size / 1e9:.2f} GB) in {time.time() - t:.0f}s")
        return target
    hits = glob.glob(str(pkg / "**" / first), recursive=True)
    if hits:
        return Path(hits[0]).parent
    raise FileNotFoundError(f"images not found in {pkg}")


def read_rows(pkg):
    with open(pkg / "splits.csv", newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    classes = json.loads((pkg / "classes.json").read_text(encoding="utf-8"))["classes"]
    return rows, classes


def select_rows(e, rows, classes):
    """Per-experiment view of the package (all options default off):
    filter_labels  keep only these disease labels
    target=source  predict the SOURCE instead of the disease (fingerprint test; no ext_test)
    classes        keep only these classes
    train_sources  train/val only from these sources (test/ext_test keep every source)
    train_frac     stratified fraction of the train split (data-efficiency curve)"""
    rows = [dict(r) for r in rows]
    if e.get("filter_labels"):
        rows = [r for r in rows if r["label"] in e["filter_labels"]]
    if e.get("target") == "source":
        rows = [r for r in rows if r["split"] != "ext_test"]
        for r in rows:
            r["disease"], r["label"] = r["label"], r["source"]
        cnt = {}
        for r in rows:
            if r["split"] == "train":
                cnt[r["label"]] = cnt.get(r["label"], 0) + 1
        classes = sorted(s for s, c in cnt.items() if c >= e.get("min_train", 30))
    if e.get("classes"):
        classes = [c for c in classes if c in e["classes"]]
    if e.get("train_sources"):
        ts = set(e["train_sources"])
        rows = [r for r in rows if r["split"] not in ("train", "val") or r["source"] in ts]
    if e.get("train_frac", 1.0) < 1.0:
        rng = random.Random(e.get("seed", CONFIG.get("seed", 42)))
        keep, by_l = [], {}
        for r in rows:
            if r["split"] == "train":
                by_l.setdefault(r["label"], []).append(r)
            else:
                keep.append(r)
        for lab, g in sorted(by_l.items()):
            g = sorted(g, key=lambda r: r["uid"])
            rng.shuffle(g)
            keep += g[:max(1, math.ceil(len(g) * e["train_frac"]))]
        rows = keep
    have = {r["label"] for r in rows if r["split"] == "train"}
    classes = [c for c in classes if c in have]
    rows = [r for r in rows if r["label"] in classes]
    return rows, classes


class Mask:
    """keep='border': only a frame of px pixels survives (background-shortcut test);
    keep='center': the frame is blanked. Applied after Normalize (0 = mean colour)."""
    def __init__(self, keep, px):
        self.keep, self.px = keep, int(px)

    def __call__(self, x):
        p = self.px
        if self.keep == "border":
            x = x.clone()
            x[:, p:-p, p:-p] = 0
            return x
        y = x.clone() * 0
        y[:, p:-p, p:-p] = x[:, p:-p, p:-p]
        return y


class Corrupt:
    """Phone-like degradations applied to the PIL image before the eval transform."""
    def __init__(self, kind):
        self.kind = kind

    def __call__(self, im):
        from PIL import Image, ImageEnhance, ImageFilter
        import io as _io
        import numpy as np
        k = self.kind
        if k == "blur":
            return im.filter(ImageFilter.GaussianBlur(2))
        if k == "jpeg_q15":
            b = _io.BytesIO(); im.save(b, "JPEG", quality=15); b.seek(0)
            return Image.open(b).convert("RGB")
        if k == "dark":
            return ImageEnhance.Brightness(im).enhance(0.45)
        if k == "lowres_64":
            w, h = im.size
            return im.resize((64, 64), Image.BILINEAR).resize((w, h), Image.BILINEAR)
        if k == "noise":
            a = np.asarray(im).astype(np.float32) / 255
            rs = np.random.RandomState(abs(hash(im.size)) % 2 ** 31)
            a = np.clip(a + rs.normal(0, 0.08, a.shape), 0, 1)
            return Image.fromarray((a * 255).astype(np.uint8))
        # held-out kinds: never used by RandomPhone in training (honest robustness check)
        if k == "motion":                          # 9-px horizontal motion blur
            a = np.asarray(im).astype(np.float32)
            n = 9
            c = np.cumsum(np.pad(a, ((0, 0), (n // 2, n // 2), (0, 0)), mode="edge"), axis=1)
            c = np.concatenate([np.zeros_like(c[:, :1]), c], axis=1)
            return Image.fromarray(np.clip((c[:, n:] - c[:, :-n]) / n, 0, 255).astype(np.uint8))
        if k == "lowcontrast":
            return ImageEnhance.Contrast(im).enhance(0.4)
        return im


CORRUPTIONS = ("blur", "jpeg_q15", "dark", "lowres_64", "noise", "motion", "lowcontrast")


class RandomPhone:
    """Training-time phone degradations with random strength (batch 2, robust distillation).
    Uses blur / jpeg / dark / lowres / noise only; 'motion' and 'lowcontrast' stay held out for evaluation."""
    def __init__(self, p=0.5):
        self.p = p

    def __call__(self, im):
        import io as _io
        import random
        import numpy as np
        from PIL import Image, ImageEnhance, ImageFilter
        if random.random() >= self.p:
            return im
        k = random.choice(("blur", "jpeg", "dark", "lowres", "noise"))
        if k == "blur":
            return im.filter(ImageFilter.GaussianBlur(random.uniform(0.5, 2.5)))
        if k == "jpeg":
            b = _io.BytesIO(); im.save(b, "JPEG", quality=random.randint(10, 60)); b.seek(0)
            return Image.open(b).convert("RGB")
        if k == "dark":
            return ImageEnhance.Brightness(im).enhance(random.uniform(0.35, 0.9))
        if k == "lowres":
            w, h = im.size
            s = random.randint(48, 160)
            return im.resize((s, s), Image.BILINEAR).resize((w, h), Image.BILINEAR)
        rng = np.random.default_rng(random.getrandbits(32))
        a = np.asarray(im).astype(np.float32) / 255
        a = np.clip(a + rng.normal(0, random.uniform(0.02, 0.10), a.shape), 0, 1)
        return Image.fromarray((a * 255).astype(np.uint8))


# =============================================================== worker
def worker(gpu_label, exp_ids):
    import numpy as np
    import torch
    torch.backends.cudnn.benchmark = True
    img_dirs = json.loads(os.environ.get("SANABEL_IMG_DIRS", "{}"))
    cache = {}
    exps = {e["id"]: e for e in CONFIG["experiments"]}
    for eid in exp_ids:
        e = exps[eid]
        pk = e.get("package") or ""
        if pk not in cache:
            cache[pk] = read_rows(find_package(pk or None))
        rows, classes = select_rows(e, *cache[pk])
        img_dir = Path(img_dirs.get(pk) or os.environ.get("SANABEL_IMG_DIR", str(IMG_DIR)))
        d = OUT / eid
        d.mkdir(parents=True, exist_ok=True)
        if (d / "status.json").exists() and json.loads((d / "status.json").read_text()).get("status") == "ok":
            continue
        t = time.time()
        save_json(d / "status.json", {"status": "running", "gpu": gpu_label, "started": time.time()})
        log(f"▶ {eid} ({e['kind']}) on GPU {gpu_label}", name=f"gpu{gpu_label}")
        try:
            seed = e.get("seed", CONFIG.get("seed", 42))
            random.seed(seed); np.random.seed(seed); torch.manual_seed(seed)
            if e["kind"] == "finetune":
                res = run_finetune(e, rows, classes, img_dir, d, gpu_label)
            elif e["kind"] == "distill":
                res = run_finetune(e, rows, classes, img_dir, d, gpu_label)
            elif e["kind"] == "probe":
                res = run_probe(e, rows, classes, img_dir, d, gpu_label)
            elif e["kind"] == "evaluate":
                res = run_evaluate(e, rows, classes, img_dir, d, gpu_label)
            else:
                raise ValueError(f"unknown kind {e['kind']}")
            save_json(d / "status.json", {"status": "ok", "gpu": gpu_label, "seconds": round(time.time() - t),
                                          **{k: res.get(k) for k in ("stopped_reason", "epochs_run")}})
            log(f"✅ {eid} done in {(time.time() - t) / 60:.1f}m | test macro-F1 "
                f"{res.get('test', {}).get('macro_f1', float('nan')):.4f}", name=f"gpu{gpu_label}")
        except Exception:
            tb = traceback.format_exc()
            save_json(d / "status.json", {"status": "error", "gpu": gpu_label, "seconds": round(time.time() - t),
                                          "error": tb[-3000:]})
            log(f"❌ {eid} failed:\n{tb}", name=f"gpu{gpu_label}")
        finally:
            torch.cuda.empty_cache()


class ImgDS:
    def __init__(self, rows, classes, img_dir, tf, draft=512):
        self.rows, self.tf, self.img_dir, self.draft = rows, tf, img_dir, draft
        self.cidx = {c: i for i, c in enumerate(classes)}

    def __len__(self):
        return len(self.rows)

    def __getitem__(self, i):
        from PIL import Image
        r = self.rows[i]
        im = Image.open(self.img_dir / f"{r['uid']}.jpg")
        im.draft("RGB", (self.draft, self.draft))      # fast JPEG decode at reduced scale
        im = im.convert("RGB")
        return self.tf(im), self.cidx[r["label"]]


def make_tf(img, mean, std, train, mask=None, corrupt=None, phone=0.0):
    from torchvision import transforms as T
    tail = [Mask(mask["keep"], mask["px"])] if mask else []
    if train:
        head = [RandomPhone(phone)] if phone else []
        return T.Compose(head + [T.RandomResizedCrop(img, scale=(0.4, 1.0)), T.RandomHorizontalFlip(),
                          T.RandomVerticalFlip(), T.RandomApply([T.RandomRotation(20)], p=0.3),
                          T.ColorJitter(0.25, 0.25, 0.2, 0.02), T.ToTensor(), T.Normalize(mean, std)] + tail)
    head = [Corrupt(corrupt)] if corrupt else []
    return T.Compose(head + [T.Resize((img, img)), T.ToTensor(), T.Normalize(mean, std)] + tail)


BASE_SPLITS = ("train", "val", "test", "ext_test")


def split_names(rows):
    """The four classic splits first, then any extra split of the package (ext2, test_new, ...)."""
    extra = sorted({r["split"] for r in rows} - set(BASE_SPLITS))
    return BASE_SPLITS + tuple(extra)


def loaders(rows, classes, img_dir, img, mean, std, bs, workers, mask=None, phone=0.0):
    import torch
    by = {s: [r for r in rows if r["split"] == s] for s in split_names(rows)}
    dl = {}
    for s, rs in by.items():
        if not rs:
            continue
        ds = ImgDS(rs, classes, img_dir, make_tf(img, mean, std, s == "train", mask=mask,
                                                 phone=phone if s == "train" else 0.0), draft=max(2 * img, 320))
        dl[s] = torch.utils.data.DataLoader(ds, batch_size=bs if s == "train" else bs * 2, shuffle=(s == "train"),
                                            num_workers=workers, pin_memory=True, drop_last=(s == "train"),
                                            persistent_workers=workers > 0)
    return by, dl


def metrics_from(probs, y, classes):
    import numpy as np
    pred = probs.argmax(1)
    k = len(classes)
    cm = np.zeros((k, k), dtype=int)
    for a, b in zip(y, pred):
        cm[a, b] += 1
    per = {}
    f1s = []
    for i, c in enumerate(classes):
        tp = cm[i, i]; fp = cm[:, i].sum() - tp; fn = cm[i, :].sum() - tp
        p = tp / (tp + fp) if tp + fp else 0.0
        r = tp / (tp + fn) if tp + fn else 0.0
        f = 2 * p * r / (p + r) if p + r else 0.0
        per[c] = {"precision": round(p, 4), "recall": round(r, 4), "f1": round(f, 4), "support": int(cm[i].sum())}
        if cm[i].sum():
            f1s.append(f)
    conf = probs.max(1)
    bins = np.linspace(0, 1, 16)
    ece = 0.0
    for lo, hi in zip(bins[:-1], bins[1:]):
        m = (conf > lo) & (conf <= hi)
        if m.any():
            ece += m.mean() * abs((pred[m] == y[m]).mean() - conf[m].mean())
    return {"n": int(len(y)), "accuracy": round(float((pred == y).mean()), 4),
            "macro_f1": round(float(np.mean(f1s)), 4) if f1s else 0.0, "ece": round(float(ece), 4),
            "per_class": per, "confusion": cm.tolist()}


def fit_temperature(logits, y):
    import torch
    lg = torch.tensor(logits, dtype=torch.float32)
    yt = torch.tensor(y)
    t = torch.ones(1, requires_grad=True)
    opt = torch.optim.LBFGS([t], lr=0.05, max_iter=200)

    def closure():
        opt.zero_grad()
        loss = torch.nn.functional.cross_entropy(lg / t.clamp(min=0.05), yt)
        loss.backward()
        return loss
    opt.step(closure)
    return float(t.detach().clamp(min=0.05))


def save_preds(path, rows, probs, classes):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["uid", "source", "label", "pred", "conf"] + [f"p_{c}" for c in classes])
        for r, p in zip(rows, probs):
            w.writerow([r["uid"], r["source"], r["label"], classes[int(p.argmax())], f"{p.max():.5f}"]
                       + [f"{x:.5f}" for x in p])


def evaluate_splits(predict_fn, by, dl, classes, d, val_logits_for_T=True, fixed_T=None):
    """predict_fn(split) -> (logits ndarray, y ndarray). Writes preds + metrics with T-scaling.
    fixed_T: use this temperature (re-evaluating an earlier model with its own calibration)."""
    import numpy as np
    out = {}
    lv, yv = predict_fn("val")
    T = fixed_T if fixed_T else (fit_temperature(lv, yv) if val_logits_for_T else 1.0)
    out["temperature"] = round(T, 4)
    for s in [x for x in by if x != "train"]:
        if s not in dl and s not in by:
            continue
        if not by.get(s):
            continue
        lg, y = (lv, yv) if s == "val" else predict_fn(s)
        z = lg - lg.max(1, keepdims=True)
        p_raw = np.exp(z) / np.exp(z).sum(1, keepdims=True)
        zt = lg / T
        zt = zt - zt.max(1, keepdims=True)
        p = np.exp(zt) / np.exp(zt).sum(1, keepdims=True)
        m = metrics_from(p, y, classes)
        m["ece_raw"] = metrics_from(p_raw, y, classes)["ece"]
        out[s] = m
        save_preds(d / f"preds_{s}.csv", by[s], p, classes)
    return out


def run_finetune(e, rows, classes, img_dir, d, gpu_label):
    import numpy as np
    import timm
    import timm.data
    import timm.optim
    import torch
    import torch.nn.functional as F
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    img = e.get("img", 224)
    kw = {"img_size": img} if "vit" in e["model"] or "dinov2" in e["model"] else {}
    model = timm.create_model(e["model"], pretrained=e.get("pretrained", True), num_classes=len(classes),
                              drop_path_rate=e.get("drop_path", 0.1 if "vit" in e["model"] else 0.2), **kw)
    if e.get("grad_ckpt"):
        model.set_grad_checkpointing(True)
    cfg = timm.data.resolve_model_data_config(model)
    model.to(dev)
    by, dl = loaders(rows, classes, img_dir, img, cfg["mean"], cfg["std"], e.get("bs", 64), e.get("workers", 2),
                     mask=e.get("mask"), phone=e.get("train_phone", 0.0))
    n_params = sum(p.numel() for p in model.parameters())
    teacher, t_norm = None, None
    if e["kind"] == "distill":                    # frozen expert from a previous kernel's output
        own = OUT / e["teacher_exp"] / "best_fp16.pt"
        hits = ([str(own)] if own.exists() else []) \
            + glob.glob(f"/kaggle/input/**/{e['teacher_exp']}/best_fp16.pt", recursive=True) \
            + glob.glob(str(Path(e.get("teacher_dir", "/nonexistent")) / "best_fp16.pt"))
        if not hits:
            raise FileNotFoundError(f"teacher weights for {e['teacher_exp']} not found")
        tkw = {"img_size": e.get("teacher_img", img)} if "vit" in e["teacher_model"] else {}
        teacher = timm.create_model(e["teacher_model"], pretrained=False, num_classes=len(classes), **tkw)
        sd = torch.load(hits[0], map_location="cpu")
        teacher.load_state_dict({k: v.float() if v.is_floating_point() else v for k, v in sd.items()})
        teacher.to(dev).eval()
        tcfg = timm.data.resolve_model_data_config(teacher)
        ms = torch.tensor(cfg["mean"], device=dev).view(1, 3, 1, 1); ss = torch.tensor(cfg["std"], device=dev).view(1, 3, 1, 1)
        mt = torch.tensor(tcfg["mean"], device=dev).view(1, 3, 1, 1); st = torch.tensor(tcfg["std"], device=dev).view(1, 3, 1, 1)
        t_norm = lambda x: (x * ss + ms - mt) / st
        log(f"{e['id']}: teacher {e['teacher_model']} from {hits[0]}", name=f"gpu{gpu_label}")
    opt = timm.optim.create_optimizer_v2(model, opt="adamw", lr=e["lr"], weight_decay=e.get("wd", 0.05),
                                         layer_decay=e.get("layer_decay"))
    for g in opt.param_groups:
        g.setdefault("lr_scale", 1.0)
    counts = np.bincount([dl["train"].dataset.cidx[r["label"]] for r in by["train"]], minlength=len(classes))
    cw = torch.tensor((counts.max() / np.maximum(counts, 1)) ** 0.5, dtype=torch.float32, device=dev)
    scaler = torch.amp.GradScaler("cuda", enabled=dev == "cuda")
    epochs, accum = e.get("epochs", 10), e.get("accum", 1)
    steps_per_epoch = max(1, len(dl["train"]) // accum)
    total, warm = epochs * steps_per_epoch, max(1, int(e.get("warmup_epochs", 1) * steps_per_epoch))
    best, best_ep, bad, step = -1.0, -1, 0, 0
    hist, stopped = [], "completed"
    ck = Path(f"/tmp/{e['id']}_best.pt")

    def predict(split, tta=False, loader=None):
        model.eval()
        L, Y = [], []
        with torch.no_grad(), torch.autocast(dev, dtype=torch.float16, enabled=dev == "cuda"):
            for x, y in (loader or dl[split]):
                x = x.to(dev, non_blocking=True)
                lg = model(x).float()
                if tta:                                  # average with the mirrored image
                    lg = (lg + model(torch.flip(x, dims=[3])).float()) / 2
                L.append(lg.cpu())
                Y.append(y)
        return torch.cat(L).numpy(), torch.cat(Y).numpy()

    for ep in range(epochs):
        if time.time() > DEADLINE - e.get("reserve_min", 20) * 60:
            stopped = "deadline"
            log(f"⏰ {e['id']}: deadline reached before epoch {ep}", name=f"gpu{gpu_label}")
            break
        model.train()
        t, seen, tl = time.time(), 0, 0.0
        opt.zero_grad(set_to_none=True)
        for i, (x, y) in enumerate(dl["train"]):
            x, y = x.to(dev, non_blocking=True), y.to(dev, non_blocking=True)
            with torch.autocast(dev, dtype=torch.float16, enabled=dev == "cuda"):
                out = model(x)
                loss = F.cross_entropy(out, y, weight=cw, label_smoothing=e.get("smoothing", 0.1))
                if teacher is not None:
                    with torch.no_grad():
                        tl_ = teacher(t_norm(x)).float()
                    T_, a_ = e.get("kd_T", 4.0), e.get("kd_alpha", 0.7)
                    kd = F.kl_div(F.log_softmax(out.float() / T_, 1), F.softmax(tl_ / T_, 1),
                                  reduction="batchmean") * T_ * T_
                    loss = a_ * kd + (1 - a_) * loss
                loss = loss / accum
            scaler.scale(loss).backward()
            if (i + 1) % accum == 0:
                f = step / warm if step < warm else 0.5 * (1 + math.cos(math.pi * (step - warm) / max(1, total - warm)))
                for g in opt.param_groups:
                    g["lr"] = e["lr"] * f * g["lr_scale"]
                scaler.unscale_(opt)
                torch.nn.utils.clip_grad_norm_(model.parameters(), e.get("clip", 1.0))
                scaler.step(opt)
                scaler.update()
                opt.zero_grad(set_to_none=True)
                step += 1
            tl += loss.item() * accum * len(y)
            seen += len(y)
        train_s = time.time() - t
        lv, yv = predict("val")
        vloss = float(F.cross_entropy(torch.tensor(lv), torch.tensor(yv)))
        m = metrics_from(np.exp(lv - lv.max(1, keepdims=True)) / np.exp(lv - lv.max(1, keepdims=True)).sum(1, keepdims=True),
                         yv, classes)
        row = {"epoch": ep + 1, "train_loss": round(tl / max(seen, 1), 5), "val_loss": round(vloss, 5),
               "val_acc": m["accuracy"], "val_macro_f1": m["macro_f1"], "lr": opt.param_groups[-1]["lr"],
               "train_s": round(train_s, 1), "imgs_per_s": round(seen / max(train_s, 1e-6), 1),
               "gpu_mem_gb": round(torch.cuda.max_memory_allocated() / 1e9, 2) if dev == "cuda" else 0}
        hist.append(row)
        with open(d / "history.csv", "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(row))
            w.writeheader(); w.writerows(hist)
        log(f"{e['id']} ep{ep + 1}/{epochs} loss {row['train_loss']:.4f} val_f1 {m['macro_f1']:.4f} "
            f"acc {m['accuracy']:.4f} {row['imgs_per_s']} img/s", name=f"gpu{gpu_label}")
        if m["macro_f1"] > best:
            best, best_ep, bad = m["macro_f1"], ep + 1, 0
            torch.save({k: v.half() if v.is_floating_point() else v for k, v in model.state_dict().items()}, ck)
        else:
            bad += 1
            if bad >= e.get("patience", 4):
                stopped = "early_stop"
                break
    if ck.exists():
        sd = torch.load(ck, map_location="cpu")
        model.load_state_dict({k: v.float() if v.is_floating_point() else v for k, v in sd.items()})
    res = evaluate_splits(lambda s: predict(s, tta=e.get("tta", False)), by, dl, classes, d)
    if e.get("eval_corruptions") and by.get("test"):
        res["corruptions"] = {}
        T_ = res.get("temperature", 1.0)
        for kind in CORRUPTIONS:
            ds = ImgDS(by["test"], classes, img_dir, make_tf(img, cfg["mean"], cfg["std"], False, mask=e.get("mask"),
                                                             corrupt=kind), draft=max(2 * img, 320))
            ldr = torch.utils.data.DataLoader(ds, batch_size=e.get("bs", 64) * 2, num_workers=e.get("workers", 2))
            lg, y = predict("test", tta=e.get("tta", False), loader=ldr)
            z = lg / T_; z = z - z.max(1, keepdims=True); p = np.exp(z) / np.exp(z).sum(1, keepdims=True)
            m_ = metrics_from(p, y, classes)
            res["corruptions"][kind] = {k: m_[k] for k in ("accuracy", "macro_f1", "ece")}
            log(f"{e['id']} corruption {kind}: f1 {m_['macro_f1']:.4f}", name=f"gpu{gpu_label}")
    res.update(id=e["id"], kind="finetune", model=e["model"], params=n_params, img=img, best_epoch=best_ep,
               best_val_f1=best, epochs_run=len(hist), stopped_reason=stopped, classes=classes,
               train_images=len(by["train"]), config=e, latency=latency(model, img, dev))
    if e.get("export_onnx"):
        try:
            m_cpu = model.float().eval().cpu()
            torch.onnx.export(m_cpu, torch.randn(1, 3, img, img), str(d / "model.onnx"), input_names=["image"],
                              output_names=["logits"], dynamic_axes={"image": {0: "batch"}, "logits": {0: "batch"}},
                              opset_version=17, dynamo=False)
            res["onnx_mb"] = round((d / "model.onnx").stat().st_size / 1e6, 2)
            save_json(d / "onnx_meta.json", {"classes": classes, "img": img, "mean": list(cfg["mean"]),
                                             "std": list(cfg["std"]), "input": "image", "output": "logits",
                                             "temperature": res.get("temperature")})
        except Exception as ex:
            res["onnx_error"] = repr(ex)[:500]
            log(f"⚠ {e['id']}: ONNX export failed: {ex!r}", name=f"gpu{gpu_label}")
    save_json(d / "metrics.json", res)
    if e.get("save_weights", True) and ck.exists():
        try:                                   # /tmp and /kaggle/working are different disks
            shutil.move(str(ck), str(d / "best_fp16.pt"))
        except Exception as ex:
            log(f"⚠ {e['id']}: could not save weights: {ex!r}", name=f"gpu{gpu_label}")
    return res


def find_weights(exp):
    """best_fp16.pt + metrics.json of an experiment from an attached earlier kernel output
    (kernel_sources) or from this run's own output (an earlier experiment on the same GPU)."""
    hits = sorted(glob.glob(f"/kaggle/input/**/{exp}/best_fp16.pt", recursive=True))
    own = OUT / exp / "best_fp16.pt"
    if own.exists():
        hits.append(str(own))
    if not hits:
        raise FileNotFoundError(f"weights for {exp} not found")
    if len(hits) > 1:
        log(f"⚠ several weights for {exp}: {hits}; using {hits[0]}")
    return Path(hits[0])


def run_evaluate(e, rows, classes, img_dir, d, gpu_label):
    """Re-evaluate a trained model (no training) on every non-train split of this package,
    with the model's own temperature. Used to test earlier models on new external sources."""
    import numpy as np
    import timm
    import timm.data
    import torch
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    w = find_weights(e["weights_exp"])
    meta = json.loads((w.parent / "metrics.json").read_text(encoding="utf-8"))
    if list(meta["classes"]) != list(classes):
        raise ValueError(f"class mismatch: model {meta['classes']} vs package {classes}")
    name, img = meta["model"], meta.get("img", 224)
    kw = {"img_size": img} if "vit" in name or "dinov2" in name else {}
    model = timm.create_model(name, pretrained=False, num_classes=len(classes), **kw)
    sd = torch.load(w, map_location="cpu")
    model.load_state_dict({k: v.float() if v.is_floating_point() else v for k, v in sd.items()})
    model.to(dev).eval()
    cfg = timm.data.resolve_model_data_config(model)
    ev_rows = [r for r in rows if r["split"] != "train"]
    by, dl = loaders(ev_rows, classes, img_dir, img, cfg["mean"], cfg["std"], e.get("bs", 64), e.get("workers", 2),
                     mask=(meta.get("config") or {}).get("mask"))
    tta = (meta.get("config") or {}).get("tta", False)

    def predict(split):
        L, Y = [], []
        with torch.no_grad(), torch.autocast(dev, dtype=torch.float16, enabled=dev == "cuda"):
            for x, y in dl[split]:
                x = x.to(dev, non_blocking=True)
                lg = model(x).float()
                if tta:
                    lg = (lg + model(torch.flip(x, dims=[3])).float()) / 2
                L.append(lg.cpu()); Y.append(y)
        return torch.cat(L).numpy(), torch.cat(Y).numpy()
    res = evaluate_splits(predict, by, dl, classes, d, fixed_T=meta.get("temperature"))
    res.update(id=e["id"], kind="evaluate", weights_exp=e["weights_exp"], weights=str(w), model=name,
               params=sum(p.numel() for p in model.parameters()), img=img, classes=classes, config=e,
               original={s: (meta.get(s) or {}).get("macro_f1") for s in ("test", "ext_test")})
    for s in ("test", "ext_test"):
        if s in res and res["original"].get(s) is not None:
            res.setdefault("reproduction_delta", {})[s] = round(res[s]["macro_f1"] - res["original"][s], 4)
    save_json(d / "metrics.json", res)
    return res


def latency(model, img, dev):
    import torch
    if dev != "cuda":
        return {}
    model.eval()
    out = {}
    with torch.no_grad(), torch.autocast("cuda", dtype=torch.float16):
        for bs in (1, 32):
            x = torch.randn(bs, 3, img, img, device=dev)
            for _ in range(5):
                model(x)
            torch.cuda.synchronize()
            ts = []
            for _ in range(20):
                t = time.time(); model(x); torch.cuda.synchronize(); ts.append(time.time() - t)
            ts.sort()
            out[f"bs{bs}_ms"] = round(ts[len(ts) // 2] * 1000, 2)
            out[f"bs{bs}_img_s"] = round(bs / ts[len(ts) // 2], 1)
    return out


def load_backbone(spec, dev):
    """spec: 'timm:<name>' or 'open_clip:<model>|<pretrained>' -> (encode_fn, mean, std, img)."""
    import torch
    kind, name = spec.split(":", 1)
    if kind == "timm":
        import timm
        import timm.data
        img = int(os.environ.get("SANABEL_PROBE_IMG", 224))
        kw = {"img_size": img} if "vit" in name else {}
        m = timm.create_model(name, pretrained=True, num_classes=0, **kw).to(dev).eval()
        cfg = timm.data.resolve_model_data_config(m)
        return (lambda x: m(x)), cfg["mean"], cfg["std"], img, sum(p.numel() for p in m.parameters())
    if kind == "open_clip":
        import open_clip
        model_name, _, pre = name.partition("|")
        m, _, pre_tf = open_clip.create_model_and_transforms(model_name, pretrained=pre or None)
        m = m.to(dev).eval()
        norm = [t for t in pre_tf.transforms if t.__class__.__name__ == "Normalize"][0]
        size = [t for t in pre_tf.transforms if t.__class__.__name__ in ("Resize", "CenterCrop")][0].size
        img = size if isinstance(size, int) else size[0]
        return (lambda x: m.encode_image(x)), list(norm.mean), list(norm.std), img, \
            sum(p.numel() for p in m.visual.parameters())
    raise ValueError(spec)


def run_probe(e, rows, classes, img_dir, d, gpu_label):
    import numpy as np
    import torch
    from sklearn.linear_model import LogisticRegression
    from sklearn.preprocessing import StandardScaler
    dev = "cuda" if torch.cuda.is_available() else "cpu"
    enc, mean, std, img, n_params = load_backbone(e["backbone"], dev)
    by, dl = loaders(rows, classes, img_dir, img, mean, std, e.get("bs", 64), e.get("workers", 2),
                     mask=e.get("mask"))
    feats = {}
    for s in dl:
        if s == "train":      # features from un-augmented train images
            from torch.utils.data import DataLoader
            ds = ImgDS(by["train"], classes, img_dir, make_tf(img, mean, std, False, mask=e.get("mask")),
                       draft=max(2 * img, 320))
            loader = DataLoader(ds, batch_size=128, num_workers=e.get("workers", 2), pin_memory=True)
        else:
            loader = dl[s]
        X, Y = [], []
        t = time.time()
        with torch.no_grad(), torch.autocast(dev, dtype=torch.float16, enabled=dev == "cuda"):
            for x, y in loader:
                f = enc(x.to(dev, non_blocking=True)).float()
                X.append(f.cpu()); Y.append(y)
        feats[s] = (torch.cat(X).numpy(), torch.cat(Y).numpy())
        log(f"{e['id']} features {s}: {feats[s][0].shape} in {time.time() - t:.0f}s", name=f"gpu{gpu_label}")
    sc = StandardScaler().fit(feats["train"][0])
    best = None
    for C in e.get("C_grid", [0.01, 0.1, 1.0]):
        clf = LogisticRegression(C=C, max_iter=3000, class_weight="balanced")
        clf.fit(sc.transform(feats["train"][0]), feats["train"][1])
        f1 = metrics_from(clf.predict_proba(sc.transform(feats["val"][0])), feats["val"][1], classes)["macro_f1"]
        log(f"{e['id']} C={C} val_f1={f1:.4f}", name=f"gpu{gpu_label}")
        if best is None or f1 > best[0]:
            best = (f1, C, clf)

    def predict(split):
        X, y = feats[split]
        return best[2].decision_function(sc.transform(X)), y

    res = evaluate_splits(predict, by, dl, classes, d)
    res.update(id=e["id"], kind="probe", backbone=e["backbone"], params=n_params, img=img, best_C=best[1],
               best_val_f1=best[0], classes=classes, train_images=len(by["train"]), config=e)
    save_json(d / "metrics.json", res)
    if e.get("save_features", True):
        np.savez_compressed(d / "features.npz", **{f"{s}_X": v[0].astype(np.float16) for s, v in feats.items()},
                            **{f"{s}_y": v[1] for s, v in feats.items()})
    return res


# =============================================================== orchestrator
def telemetry(stop):
    with open(OUT / "gpu_telemetry.csv", "a") as f:
        f.write("t_min,gpu,util_pct,mem_used_mb,temp_c,power_w\n")
        while not stop.is_set():
            try:
                q = subprocess.run(["nvidia-smi", "--query-gpu=index,utilization.gpu,memory.used,temperature.gpu,power.draw",
                                    "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=20).stdout
                for line in q.strip().splitlines():
                    f.write(f"{(time.time() - T0) / 60:.2f},{line.replace(' ', '')}\n")
                f.flush()
            except Exception:
                pass
            stop.wait(30)


def env_info():
    info = {"python": sys.version.split()[0]}
    for m in ("torch", "torchvision", "timm", "open_clip", "sklearn", "numpy", "PIL"):
        try:
            info[m] = __import__(m).__version__
        except Exception as ex:
            info[m] = f"missing: {ex!r}"[:120]
    try:
        import torch
        info["gpus"] = [torch.cuda.get_device_name(i) for i in range(torch.cuda.device_count())]
    except Exception:
        info["gpus"] = []
    info["cpus"] = os.cpu_count()
    return info


def ensure_packages():
    need = []
    try:
        import timm  # noqa
    except Exception:
        need.append("timm")
    if any(e.get("backbone", "").startswith("open_clip") for e in CONFIG["experiments"]):
        try:
            import open_clip  # noqa
        except Exception:
            need.append("open_clip_torch")
    if need:
        log(f"pip install {need}")
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", *need], check=False)


def main():
    log(f"Sanabel kernel start | experiments: {[e['id'] for e in CONFIG['experiments']]}")
    ensure_packages()
    info = env_info()
    save_json(OUT / "env.json", info)
    log(f"env: {info}")
    pkg = find_package()
    rows, classes = read_rows(pkg)
    img_dir = prepare_images(pkg, rows)
    log(f"data: {len(rows)} images, classes={classes}, img_dir={img_dir}")
    img_dirs = {"": str(img_dir)}
    for name in sorted({e["package"] for e in CONFIG["experiments"] if e.get("package")}):
        try:
            pk = find_package(name)
            r2, c2 = read_rows(pk)
            img_dirs[name] = str(prepare_images(pk, r2, IMG_DIR.parent / f"{IMG_DIR.name}_{name}"))
            log(f"package {name}: {len(r2)} images, classes={c2}, img_dir={img_dirs[name]}")
        except Exception as ex:
            log(f"⚠ package {name} unavailable: {ex!r}")
    os.environ["SANABEL_IMG_DIRS"] = json.dumps(img_dirs)
    n_gpu = max(1, len(info.get("gpus", [])))
    queues = {}
    for e in CONFIG["experiments"]:
        queues.setdefault(int(e.get("gpu", 0)) % n_gpu, []).append(e["id"])
    stop = threading.Event()
    th = threading.Thread(target=telemetry, args=(stop,), daemon=True)
    th.start()
    me = globals().get("__file__")
    procs = []
    if me and os.path.exists(me) and CONFIG.get("parallel", True):
        for g, ids in sorted(queues.items()):
            envv = dict(os.environ, CUDA_VISIBLE_DEVICES=str(g), SANABEL_T0=str(T0),
                        SANABEL_IMG_DIR=str(img_dir), SANABEL_IMG_DIRS=json.dumps(img_dirs),
                        SANABEL_CONFIG=json.dumps(CONFIG))
            procs.append(subprocess.Popen([sys.executable, me, "--worker", str(g), ",".join(ids)], env=envv))
            log(f"GPU {g}: {ids}")
        for p in procs:
            p.wait()
    else:
        os.environ["SANABEL_IMG_DIR"] = str(img_dir)
        for g, ids in sorted(queues.items()):
            worker(g, ids)
    stop.set()
    summary = {"seconds": round(time.time() - T0), "env": info, "classes": classes, "experiments": {}}
    for e in CONFIG["experiments"]:
        d = OUT / e["id"]
        st = json.loads((d / "status.json").read_text()) if (d / "status.json").exists() else {"status": "missing"}
        m = json.loads((d / "metrics.json").read_text()) if (d / "metrics.json").exists() else {}
        summary["experiments"][e["id"]] = {"status": st.get("status"), "seconds": st.get("seconds"),
                                           "test_macro_f1": m.get("test", {}).get("macro_f1"),
                                           "test_acc": m.get("test", {}).get("accuracy"),
                                           "ext_macro_f1": m.get("ext_test", {}).get("macro_f1"),
                                           "ext2_macro_f1": m.get("ext2", {}).get("macro_f1"),
                                           "test_new_macro_f1": m.get("test_new", {}).get("macro_f1"),
                                           "params": m.get("params")}
    save_json(OUT / "summary.json", summary)
    log("summary: " + json.dumps(summary["experiments"]))
    log("Sanabel kernel done")


if __name__ == "__main__":
    if len(sys.argv) >= 4 and sys.argv[1] == "--worker":
        worker(sys.argv[2], sys.argv[3].split(","))
    else:
        main()
