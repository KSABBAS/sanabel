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
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
SITE = REPO / "site"
OUT = REPO / "release" / "Sanabel"
DRIVE = Path("G:/My Drive/Sanabel/release")

README = """سنابل · Sanabel
================

[عربي]
- Sanabel_Summary_AR.png / Sanabel_Summary.pdf : ملخص المشروع في صفحة واحدة.
- Sanabel_Report_AR.pdf : تقرير المشروع الكامل (عربي). Sanabel_Report_EN.pdf : النسخة الإنجليزية.
- Sanabel_Paper.pdf : الورقة البحثية (إنجليزي).
- sanabel.apk : تطبيق أندرويد. افتحه على الهاتف واسمح بالتثبيت من هذا المصدر. يعمل دون إنترنت.
- Sanabel_Audit_Notebook.ipynb : دفتر Kaggle يعيد حساب أرقام التدقيق من البيانات العامة الأصلية. ارفعه على Kaggle وأضف المصادر التسعة المذكورة فيه ثم Run All.
- Sanabel_Website.zip : الموقع كاملًا. فك الضغط وافتح index.html.
  * الصفحة الرئيسية وصفحة النتائج تعملان مباشرة من الملفات.
- للنشر على الإنترنت: ارفع محتوى مجلد website كما هو إلى Netlify أو Cloudflare Pages أو GitHub Pages.

[English]
- Sanabel_Summary_EN.png / Sanabel_Summary.pdf : one-page summary.
- Sanabel_Report_EN.pdf : full project report (English). Sanabel_Report_AR.pdf : Arabic version.
- Sanabel_Paper.pdf : research paper.
- Sanabel_Audit_Notebook.ipynb : upload to Kaggle, attach the nine public datasets it lists, and Run All to recompute the audit numbers yourself.
- sanabel.apk : Android app. Open it on the phone and allow installation from this source. Works offline.
- Sanabel_Website.zip : the whole website. Unzip and open index.html.
  * The home page and the results page work directly from the files.
- To publish online: upload the contents of the website folder as-is to Netlify, Cloudflare Pages or GitHub Pages.
"""

DOCS = ["Sanabel_Paper.pdf", "Sanabel_Report_AR.pdf", "Sanabel_Report_EN.pdf", "Sanabel_Summary.pdf",
        "Sanabel_Summary_AR.png", "Sanabel_Summary_EN.png", "sanabel.apk", "Sanabel_Audit_Notebook.ipynb"]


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
    missing = [p for p in ("index.html", "downloads/Sanabel_Paper.pdf") if not (web / p).exists()]
    if missing:
        sys.exit(f"missing in site/: {missing}")
    for name in DOCS:
        src = SITE / "downloads" / name
        if src.exists():
            shutil.copy2(src, OUT / name)
        else:
            print(f"  (not yet available: {name})")
    (OUT / "README.txt").write_text(README, encoding="utf-8")
    z = OUT / "Sanabel_Website.zip"
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(web.rglob("*")):
            if p.is_file() and p.suffix != ".apk":          # the APK is sent separately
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
