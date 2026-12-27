"""Assemble the shareable release:

  release/Sanabel/
    website/                  the full static site (upload as-is to Netlify, Cloudflare Pages, GitHub Pages or any server)
    Sanabel_Website.zip       the same, zipped (for sending as one file)
    Sanabel_Paper.pdf, Sanabel_Report_AR.pdf, Sanabel_Report_EN.pdf, Sanabel_Summary.pdf
    Sanabel_Summary_AR.png, Sanabel_Summary_EN.png   (one-page images for messaging apps)
    sanabel.apk               (if the CI build has been downloaded to site/downloads/)
    README.txt                what each file is, in Arabic and English

Then copies the folder to Drive (Sanabel/release) unless --no-drive.

    python scripts/figures.py && python scripts/build_docs.py && python scripts/build_release.py
"""
import gzip
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SITE = REPO / "site"
OUT = REPO / "release" / "Sanabel"
DRIVE = Path("G:/My Drive/Sanabel/release")
PROJECT = Path("G:/My Drive/Sanabel")

# the source code (see CODE.md) and the lists it runs on: name in data/ -> file on the project's Drive
CODE = ["src", "notebooks", "scripts", "experiments", "control", "app", "requirements.txt", "CODE.md", "LICENSE"]
DATA_FILES = {
    "ledger.csv.gz": "data/work/ledger.csv.gz",
    "pairs.csv.gz": "data/work/dedup/pairs.csv",
    "splits.csv": "data/packages/sanabel-clean/splits.csv",
    "splits_naive.csv.gz": "data/packages/sanabel-naive2/splits.csv",
    "ledger_v2.csv.gz": "data/work_v2/ledger.csv.gz",
    "splits_v2.csv.gz": "data/packages/sanabel-v2/splits.csv",
    "predictions_E28_ext2.csv.gz": "results/E28/preds_ext2.csv",
}


def data_bytes(name):
    raw = (PROJECT / DATA_FILES[name]).read_bytes()
    packed = name.endswith(".gz") and not DATA_FILES[name].endswith(".gz")
    return gzip.compress(raw, 9, mtime=0) if packed else raw


def source_zip(path):
    files = subprocess.run(["git", "ls-files", "-co", "--exclude-standard", "--", *CODE], cwd=REPO,
                           check=True, capture_output=True, text=True, encoding="utf-8").stdout.splitlines()
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        for f in files:
            if (REPO / f).is_file():
                zf.write(REPO / f, f"Sanabel_Source_Code/{f}")
        for name in DATA_FILES:
            zf.writestr(f"Sanabel_Source_Code/data/{name}", data_bytes(name))

README = """سنابل · Sanabel
================

[عربي]
- Sanabel_Summary_AR.png / Sanabel_Summary.pdf : ملخص المشروع في صفحة واحدة.
- Sanabel_Report_AR.pdf : تقرير المشروع الكامل (عربي). Sanabel_Report_EN.pdf : النسخة الإنجليزية.
- Sanabel_Paper.pdf : الورقة البحثية (إنجليزي).
- sanabel.apk : تطبيق أندرويد. افتحه على الهاتف واسمح بالتثبيت من هذا المصدر. يعمل دون إنترنت.
- Sanabel_Audit_Notebook.ipynb : دفتر Kaggle يعيد حساب أرقام التدقيق من البيانات العامة الأصلية. ارفعه على Kaggle وأضف المصادر التسعة المذكورة فيه ثم Run All.
- Sanabel_Source_Code.zip : الكود المصدري كاملًا (التنظيف والتدقيق والتدريب والتطبيق) مع قوائم البيانات. ابدأ من CODE.md.
- Sanabel_Website.zip : الموقع كاملًا. فك الضغط وافتح index.html.
  * الصفحة الرئيسية وصفحة النتائج تعملان مباشرة من الملفات.
- للنشر على الإنترنت: ارفع محتوى مجلد website كما هو إلى Netlify أو Cloudflare Pages أو GitHub Pages.

[English]
- Sanabel_Summary_EN.png / Sanabel_Summary.pdf : one-page summary.
- Sanabel_Report_EN.pdf : full project report (English). Sanabel_Report_AR.pdf : Arabic version.
- Sanabel_Paper.pdf : research paper.
- Sanabel_Audit_Notebook.ipynb : upload to Kaggle, attach the nine public datasets it lists, and Run All to recompute the audit numbers yourself.
- sanabel.apk : Android app. Open it on the phone and allow installation from this source. Works offline.
- Sanabel_Source_Code.zip : all the source code (cleaning, audit, training, app) with the data lists. Start at CODE.md.
- Sanabel_Website.zip : the whole website. Unzip and open index.html.
  * The home page and the results page work directly from the files.
- To publish online: upload the contents of the website folder as-is to Netlify, Cloudflare Pages or GitHub Pages.
"""

DOCS = ["Sanabel_Paper.pdf", "Sanabel_Report_AR.pdf", "Sanabel_Report_EN.pdf", "Sanabel_Summary.pdf",
        "Sanabel_Summary_AR.png", "Sanabel_Summary_EN.png", "sanabel.apk", "Sanabel_Audit_Notebook.ipynb",
        "Sanabel_Source_Code.zip"]


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    web = OUT / "website"
    shutil.copytree(SITE, web, ignore=shutil.ignore_patterns("*.md", ".DS_Store", "model", "samples"))
    # a broken script blanks a whole page: refuse to build
    for script in (SITE / "assets/js").glob("*.js"):
        subprocess.run(["node", "--check", str(script)], check=True)
    # everything the site offers as a download
    data = Path("G:/My Drive/Sanabel/data")
    for src, name in ((SITE / "model/model.onnx", "Sanabel_Model.onnx"), (data / "work/ledger.csv.gz", "Sanabel_Audit_Ledger.csv.gz"),
                      (data / "packages/sanabel-clean/splits.csv", "Sanabel_Benchmark_Split.csv")):
        shutil.copy2(src, web / "downloads" / name)
    source_zip(web / "downloads" / "Sanabel_Source_Code.zip")
    missing = [p for p in ("index.html", "downloads/Sanabel_Paper.pdf") if not (web / p).exists()]
    if missing:
        sys.exit(f"missing in site/: {missing}")
    for name in DOCS:
        src = web / "downloads" / name
        if src.exists():
            shutil.copy2(src, OUT / name)
        else:
            print(f"  (not yet available: {name})")
    (OUT / "README.txt").write_text(README, encoding="utf-8")
    z = OUT / "Sanabel_Website.zip"
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(web.rglob("*")):
            if p.is_file() and p.suffix != ".apk" and p.name != "Sanabel_Source_Code.zip":   # sent separately
                zf.write(p, Path("Sanabel_Website") / p.relative_to(web))
    total = sum(p.stat().st_size for p in OUT.rglob("*") if p.is_file())
    print(f"release/Sanabel: {len(list(OUT.iterdir()))} items, {total / 1e6:.1f} MB; website zip {z.stat().st_size / 1e6:.1f} MB")
    for p in sorted(OUT.iterdir()):
        if p.is_file():
            print(f"  {p.name:28s} {p.stat().st_size / 1e6:6.2f} MB")
    if "--no-drive" not in sys.argv and DRIVE.parent.exists():
        if DRIVE.exists():
            shutil.rmtree(DRIVE)
        shutil.copytree(OUT, DRIVE)
        print(f"copied to {DRIVE}")


if __name__ == "__main__":
    main()
