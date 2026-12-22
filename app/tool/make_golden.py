"""Write assets/golden/expected.json: Python onnxruntime outputs for the bundled samples and a few synthetic
images, using the evaluation preprocessing (PIL bilinear resize to 224, ImageNet mean/std). The app's
integration test compares its on-device outputs with these. Usage: python tool/make_golden.py <app dir>"""
import json, sys
from pathlib import Path
import numpy as np, onnxruntime as ort
from PIL import Image

app = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
meta = json.loads((app / "assets/model/onnx_meta.json").read_text(encoding="utf-8"))
sess = ort.InferenceSession(str(app / "assets/model/model.onnx"), providers=["CPUExecutionProvider"])
S, mean, std, T = meta["img"], np.array(meta["mean"]), np.array(meta["std"]), meta.get("temperature", 1.0)
gold = app / "assets/golden"; gold.mkdir(parents=True, exist_ok=True)

rng = np.random.default_rng(7)
def synth(w, h):                       # smooth colour field + leaf-like stripes, deterministic
    y, x = np.mgrid[0:h, 0:w] / max(w, h)
    base = np.stack([0.35 + 0.2 * np.sin(6 * x + 1), 0.55 + 0.25 * np.sin(5 * y), 0.25 + 0.1 * np.cos(9 * x * y)], -1)
    stripes = 0.15 * (np.sin(60 * x + 8 * y) > 0.6)[..., None] * np.array([0.9, 0.6, -0.2])
    noise = rng.normal(0, 0.03, (h, w, 3))
    return Image.fromarray((np.clip(base + stripes + noise, 0, 1) * 255).astype(np.uint8))

items = []
files = sorted((app / "assets/samples").glob("*.jpg"))
for i, (w, h) in enumerate([(224, 224), (640, 480), (1200, 900), (300, 520), (150, 120)]):
    p = gold / f"synthetic_{i}_{w}x{h}.png"; synth(w, h).save(p); files.append(p)
for f in files:
    im = Image.open(f).convert("RGB").resize((S, S), Image.BILINEAR)
    x = ((np.asarray(im, dtype=np.float32) / 255.0 - mean) / std).transpose(2, 0, 1)[None].astype(np.float32)
    z = sess.run([meta["output"]], {meta["input"]: x})[0][0] / T
    p = np.exp(z - z.max()); p /= p.sum()
    k = int(p.argmax())
    items.append({"asset": f.relative_to(app).as_posix(), "top": meta["classes"][k], "conf": float(p[k]),
                  "probs": {c: float(v) for c, v in zip(meta["classes"], p)}})
    print(f"{f.name:32s} {meta['classes'][k]:22s} {p[k]:.3f}")
(gold / "expected.json").write_text(json.dumps({"model": meta.get("exp"), "items": items}, indent=1), encoding="utf-8")
