"""Build the shareable documents as HTML and PDF (headless Edge), into site/downloads/:

  Sanabel_Paper.pdf          paper/sanabel_paper_en.md with the key figures
  Sanabel_Report_EN.pdf      project report (English)
  Sanabel_Report_AR.pdf      project report (Arabic)
  Sanabel_Summary.pdf        one page per language (+ PNG images for messaging apps)

    python scripts/figures.py && python scripts/build_docs.py
"""
import json
import re
import subprocess
import sys
from pathlib import Path

import markdown

sys.path.insert(0, str(Path(__file__).resolve().parent))
from report_text import REPORT, SUMMARY, SUPERVISOR  # noqa: E402

REPO = Path(__file__).resolve().parents[1]
OUT = REPO / "site" / "downloads"
BUILD = REPO / "share" / "build"
EDGE = next(p for p in [Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
                        Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe")] if p.exists())
FONT = (REPO / "site/assets/fonts/Cairo.ttf").as_uri()


def figs():
    s = (REPO / "site/assets/js/figs.js").read_text(encoding="utf-8")
    return json.loads(s[s.index("=") + 1:].rstrip().rstrip(";"))


def pdf(html_path, pdf_path, png=None, size="1240,1754"):
    prof = BUILD / "edge-profile"
    args = [str(EDGE), "--headless=new", "--disable-gpu", f"--user-data-dir={prof}", "--no-pdf-header-footer",
            "--virtual-time-budget=5000", f"--print-to-pdf={pdf_path}", html_path.as_uri()]
    subprocess.run(args, check=True, timeout=180, capture_output=True)
    if png:
        subprocess.run([str(EDGE), "--headless=new", "--disable-gpu", f"--user-data-dir={prof}", "--hide-scrollbars",
                        f"--window-size={size}", "--virtual-time-budget=5000", f"--screenshot={png}", html_path.as_uri()],
                       check=True, timeout=180, capture_output=True)
    print(f"  {pdf_path.relative_to(REPO)}  {pdf_path.stat().st_size / 1e6:.2f} MB")


# ------------------------------------------------------------------------------------------------- paper
PAPER_CSS = """
@page { size: A4; margin: 18mm 17mm 18mm 17mm; }
body { font-family: Cambria, Georgia, 'Times New Roman', serif; font-size: 10.4pt; line-height: 1.5; color: #111; }
h1 { font-size: 17pt; line-height: 1.3; text-align: center; margin: 0 0 6pt; }
.authors { text-align: center; font-size: 10.5pt; margin: 0 0 4pt; }
.affil { text-align: center; font-size: 9.5pt; color: #444; margin: 0 0 14pt; }
h2 { font-size: 12.5pt; margin: 16pt 0 5pt; border-bottom: 0.6pt solid #999; padding-bottom: 2pt; }
h3 { font-size: 11pt; margin: 12pt 0 4pt; }
p { margin: 0 0 6pt; text-align: justify; }
ul, ol { margin: 0 0 6pt; padding-left: 18pt; }
li { margin-bottom: 2pt; }
table { border-collapse: collapse; margin: 6pt auto 8pt; font-size: 8.6pt; page-break-inside: avoid; }
th, td { border-top: 0.5pt solid #bbb; border-bottom: 0.5pt solid #bbb; padding: 2.5pt 6pt; text-align: left; }
th { background: #f2f2f2; }
code { font-family: Consolas, monospace; font-size: 8.6pt; }
hr { border: 0; border-top: 0.6pt solid #ccc; margin: 10pt 0; }
figure { margin: 8pt 0 10pt; page-break-inside: avoid; }
figure svg { width: 100%; height: auto; }
figcaption { font-size: 9pt; color: #333; margin-top: 2pt; }
.abstract { background: #f7f7f4; padding: 8pt 12pt; border-left: 2pt solid #1f4d2b; }
em { color: #222; }
"""


def build_paper(F):
    md = (REPO / "paper/sanabel_paper_en.md").read_text(encoding="utf-8")
    title = md.splitlines()[0].lstrip("# ").strip()
    body = md.split("\n", 1)[1]
    body = body[max(body.find("*Draft v"), 0):]      # authors are set from report_text, not from the markdown header
    body = re.sub(r"^\*Draft v[^\n]*\*\n", "", body.lstrip(), count=1, flags=re.M)

    def fig(m):
        key, cap = m.group(1).strip(), m.group(2).strip()
        return f'\n<figure>{F[key]["en"]}<figcaption>{markdown.markdown(cap)[3:-4]}</figcaption></figure>\n'
    body = re.sub(r"<!-- FIG:(\w+) \| (.*?) -->", fig, body)
    # python-markdown needs a blank line before a list that follows a paragraph
    out, prev = [], ""
    for line in body.splitlines():
        if re.match(r"^\s*([-*]|\d+\.) ", line) and prev.strip() and not re.match(r"^\s*([-*]|\d+\.) ", prev):
            out.append("")
        out.append(line)
        prev = line
    body = "\n".join(out)
    html = markdown.markdown(body, extensions=["tables", "sane_lists"])
    # wrap the abstract
    html = re.sub(r"(<h2>Abstract</h2>)(.*?)(<hr />)", r'\1<div class="abstract">\2</div>\3', html, count=1, flags=re.S)
    team = REPORT["team"]["en"]
    doc = (f'<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>{title}</title>'
           f'<style>@font-face{{font-family:Cairo;src:url("{FONT}")}}{PAPER_CSS}</style></head><body>'
           f'<h1>{title}</h1><p class="authors">{", ".join(team) if team else "Sanabel team"}</p>'
           f'<p class="affil">Graduation project, Faculty of Computers and Artificial Intelligence, 2026 · Supervisor: {SUPERVISOR["en"]} · Draft v0.4</p>'
           f'{html}</body></html>')
    p = BUILD / "paper.html"
    p.write_text(doc, encoding="utf-8")
    pdf(p, OUT / "Sanabel_Paper.pdf")


# ------------------------------------------------------------------------------------------------ report
REPORT_CSS = """
@font-face { font-family: Cairo; src: url("%FONT%"); font-weight: 200 1000; }
@page { size: A4; margin: 16mm 16mm 16mm 16mm; }
* { box-sizing: border-box; }
body { font-family: Cairo, 'Segoe UI', sans-serif; font-size: 10.6pt; line-height: 1.7; color: #191919; margin: 0; }
@page :first { margin: 0; }
.cover { width: 210mm; height: 296mm; display: flex; flex-direction: column; justify-content: space-between;
  page-break-after: always; background: #1f4d2b; color: #f3efe3; margin: 0; padding: 26mm 22mm; }
.cover .top { display: flex; align-items: center; gap: 12px; font-weight: 800; font-size: 15pt; color: #c99a2e; }
.cover img { width: 46px; height: 46px; border-radius: 10px; }
.cover h1 { font-size: 30pt; line-height: 1.25; margin: 0 0 14pt; color: #fff; }
.cover .sub { font-size: 13pt; color: #e6e1d2; max-width: 150mm; }
.cover .meta { font-size: 10.5pt; color: #c9c3b1; border-top: 1px solid rgba(255,255,255,.25); padding-top: 12pt; }
h2 { font-size: 16pt; color: #1f4d2b; margin: 18pt 0 6pt; page-break-after: avoid; }
h2 .n { color: #c99a2e; margin-inline-end: 8px; }
h3 { font-size: 12pt; margin: 12pt 0 4pt; page-break-after: avoid; }
p { margin: 0 0 7pt; }
ul { margin: 0 0 8pt; padding-inline-start: 18pt; }
li { margin-bottom: 3pt; }
.key { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8pt; margin: 10pt 0 12pt; }
.key div { border: 1px solid #e4dfd2; border-radius: 8pt; padding: 8pt 10pt; background: #fbfaf6; }
.key b { display: block; font-size: 18pt; color: #1f4d2b; line-height: 1.2; }
.key span { font-size: 9pt; color: #5f5f5a; line-height: 1.45; display: block; }
figure { margin: 8pt 0 12pt; page-break-inside: avoid; border: 1px solid #e4dfd2; border-radius: 8pt; padding: 8pt 10pt; }
figure svg { width: 100%; height: auto; }
figcaption { font-size: 8.8pt; color: #5f5f5a; border-top: 1px solid #eee; padding-top: 4pt; margin-top: 4pt; }
table { width: 100%; border-collapse: collapse; font-size: 9.2pt; margin: 6pt 0 10pt; page-break-inside: avoid; }
th, td { border-bottom: 1px solid #e4dfd2; padding: 4pt 6pt; text-align: start; }
th { color: #5f5f5a; font-weight: 700; }
.steps { counter-reset: s; list-style: none; padding: 0; }
.steps li { position: relative; padding-inline-start: 30pt; margin-bottom: 8pt; }
.steps li::before { counter-increment: s; content: counter(s); position: absolute; inset-inline-start: 0; top: 1pt;
  width: 20pt; height: 20pt; border-radius: 50%; background: #1f4d2b; color: #fff; font-weight: 700; font-size: 9.5pt;
  display: flex; align-items: center; justify-content: center; }
.shots { display: flex; gap: 10pt; justify-content: center; margin: 8pt 0 12pt; page-break-inside: avoid; }
.shots img { width: 52mm; border-radius: 10pt; border: 6px solid #111; }
.note { font-size: 9pt; color: #5f5f5a; }
.pb { page-break-before: always; }
.gal { display: grid; grid-template-columns: repeat(6, 1fr); gap: 5pt; margin: 4pt 0 8pt; }
.gc { border: 1px solid #e4dfd2; border-radius: 6pt; overflow: hidden; page-break-inside: avoid; }
.gc.bad { border-color: #e5b597; }
.gc img { width: 100%; aspect-ratio: 1; object-fit: cover; display: block; }
.gt { padding: 3pt 4pt; font-size: 6.6pt; line-height: 1.35; display: flex; flex-direction: column; }
.gt em { font-style: normal; font-weight: 700; color: #1f4d2b; }
.gc.bad .gt em { color: #b4541a; }
.ltr { direction: ltr; unicode-bidi: embed; }
"""


def shots(names):
    d = REPO / "site/assets/app"
    imgs = [d / f"{n}.png" for n in names if (d / f"{n}.png").exists()]
    return "".join(f'<img src="{p.as_uri()}">' for p in imgs)


NAMES = {"en": {"yellow_rust": "Yellow rust", "leaf_rust": "Leaf rust", "stem_rust": "Stem rust",
                "powdery_mildew": "Powdery mildew", "septoria": "Septoria", "tan_spot": "Tan spot", "blast": "Wheat blast",
                "fusarium_head_blight": "Fusarium HB", "healthy": "Healthy"},
         "ar": {"yellow_rust": "صدأ أصفر", "leaf_rust": "صدأ الأوراق", "stem_rust": "صدأ الساق", "powdery_mildew": "بياض دقيقي",
                "septoria": "سبتوريا", "tan_spot": "تبقع أسمر", "blast": "بلاست", "fusarium_head_blight": "لفحة فيوزارية",
                "healthy": "سليم"}}


def gallery_html(lang):
    s = (REPO / "site/assets/js/gallery.js").read_text(encoding="utf-8")
    G = json.loads(s[s.index("=") + 1:].rstrip().rstrip(";"))
    N = NAMES[lang]
    L = {"en": ("Internal test (training sources, unseen images)", "Bangladesh (never used in training)", "truth", "model",
                "correct", "wrong", "not sure",
                "Real accuracy on all images from these sources: {a}% internal ({an} images), {b}% Bangladesh ({bn})."),
         "ar": ("اختبار داخلي (مصادر التدريب، صور لم تُرَ)", "بنجلاديش (لم تُستخدم في التدريب)", "الحقيقة", "النموذج",
                "صحيح", "خطأ", "غير متأكد",
                "الدقة الحقيقية على كل صور هذه المصادر: {a}% داخليًا ({an} صورة)، و{b}% في بنجلاديش ({bn}).")}[lang]
    out = []
    for pool, title in (("internal", L[0]), ("bangladesh", L[1])):
        cards = []
        for e in [x for x in G["items"] if x["pool"] == pool]:
            img = (REPO / "site" / e["img"]).as_uri()
            tag = (L[4] if e["correct"] else L[5]) + (f" · {L[6]}" if e["unsure"] else "")
            cards.append(f'<div class="gc {"ok" if e["correct"] else "bad"}"><img src="{img}"><div class="gt">'
                         f'<span>{L[2]}: <b>{N[e["label"]]}</b></span><span>{L[3]}: <b>{N[e["pred"]]}</b> '
                         f'<i class="ltr">{round(100 * e["conf"])}%</i></span><em>{tag}</em></div></div>')
        out.append(f'<h3>{title}</h3><div class="gal">{"".join(cards)}</div>')
    A = G["accuracy"]
    out.append('<p class="note">' + L[7].replace("{a}", f"{100 * A['internal_open']:.1f}").replace("{an}", str(A["internal_open_n"]))
               .replace("{b}", f"{100 * A['bangladesh']:.1f}").replace("{bn}", str(A["bangladesh_n"])) + "</p>")
    return "".join(out)


def build_report(F, lang):
    R = REPORT[lang]
    ar = lang == "ar"
    parts = []
    team = REPORT["team"][lang]
    parts.append(f'''<section class="cover"><div class="top"><img src="{(REPO / "site/assets/icon-256.png").as_uri()}">{R["brand"]}</div>
      <div><h1>{R["title"]}</h1><p class="sub">{R["subtitle"]}</p></div>
      <div class="meta">{R["meta"]}{("<br>" + "، ".join(team) if ar else "<br>" + ", ".join(team)) if team else ""}</div></section>''')
    for i, sec in enumerate(R["sections"], 1):
        html = sec["html"]
        html = re.sub(r"\{fig:(\w+)\}", lambda m: f'<figure>{F[m.group(1)][lang]}<figcaption>{R["caps"][m.group(1)]}</figcaption></figure>', html)
        html = html.replace("{gallery}", gallery_html(lang)) if "{gallery}" in html else html
        html = html.replace("{shots}", f'<div class="shots">{shots(["01_home_ar" if ar else "07_home_en", "02_result_ar" if ar else "08_result_en", "05_about_ar" if ar else "06_about_en"])}</div>')
        parts.append(f'<section{" class=pb" if sec.get("pb") else ""}><h2><span class="n">{i:02d}</span>{sec["h"]}</h2>{html}</section>')
    doc = (f'<!DOCTYPE html><html lang="{lang}" dir="{"rtl" if ar else "ltr"}"><head><meta charset="utf-8">'
           f'<title>{R["title"]}</title><style>{REPORT_CSS.replace("%FONT%", FONT)}</style></head><body>'
           + "".join(parts) + "</body></html>")
    p = BUILD / f"report_{lang}.html"
    p.write_text(doc, encoding="utf-8")
    pdf(p, OUT / f"Sanabel_Report_{lang.upper()}.pdf")


# ----------------------------------------------------------------------------------------------- summary
SUMMARY_CSS = """
.team { font-size: 8.5pt; font-weight: 700; margin: 6pt 0 3pt; }
@font-face { font-family: Cairo; src: url("%FONT%"); font-weight: 200 1000; }
@page { size: A4; margin: 0; }
* { box-sizing: border-box; }
body { margin: 0; font-family: Cairo, 'Segoe UI', sans-serif; color: #191919; }
.page { width: 210mm; height: 296mm; padding: 13mm 14mm; display: flex; flex-direction: column; gap: 4mm;
  page-break-after: always; background: #f7f4ec; overflow: hidden; }
.head { display: flex; align-items: center; gap: 10px; color: #1f4d2b; font-weight: 800; font-size: 14pt; }
.head img { width: 34px; height: 34px; border-radius: 8px; }
.head small { margin-inline-start: auto; font-weight: 600; color: #5f5f5a; font-size: 9pt; }
h1 { font-size: 21pt; line-height: 1.3; margin: 1mm 0 0; }
.lead { font-size: 10.5pt; color: #46463f; line-height: 1.65; margin: 0; }
.key { display: grid; grid-template-columns: repeat(4, 1fr); gap: 3mm; }
.key div { background: #fff; border: 1px solid #e4dfd2; border-radius: 8pt; padding: 6pt 8pt; }
.key b { display: block; font-size: 17pt; color: #1f4d2b; line-height: 1.2; }
.key span { font-size: 8.2pt; color: #5f5f5a; line-height: 1.4; display: block; }
.grid { display: grid; grid-template-columns: 1fr 1fr; gap: 4mm; }
.box { background: #fff; border: 1px solid #e4dfd2; border-radius: 8pt; padding: 6pt 9pt; }
.box h3 { margin: 0 0 2pt; font-size: 10.5pt; color: #1f4d2b; }
.box svg { width: 100%; height: auto; }
.box.wide { grid-column: 1 / -1; }
.box.wide svg { width: 78%; display: block; margin: 0 auto; }
.box p, .box li { font-size: 8.8pt; line-height: 1.55; margin: 0; }
.box ul { margin: 0; padding-inline-start: 14pt; }
.foot { margin-top: auto; font-size: 8pt; color: #5f5f5a; display: flex; justify-content: space-between; border-top: 1px solid #e4dfd2; padding-top: 3mm; }
"""


def build_summary(F):
    pages = []
    for lang in ("ar", "en"):
        S = SUMMARY[lang]
        ar = lang == "ar"
        key = "".join(f'<div><b dir="ltr">{v}</b><span>{l}</span></div>' for v, l in S["key"])
        boxes = "".join(f'<div class="box{" wide" if len(bx) > 3 and bx[3] else ""}"><h3>{bx[0]}</h3>'
                        f'{F[bx[1]][lang] if bx[1] else ""}{bx[2]}</div>' for bx in S["boxes"])
        pages.append(f'''<div class="page" lang="{lang}" dir="{"rtl" if ar else "ltr"}">
          <div class="head"><img src="{(REPO / "site/assets/icon-256.png").as_uri()}">{S["brand"]}<small>{S["tag"]}</small></div>
          <h1>{S["h1"]}</h1><p class="lead">{S["lead"]}</p><div class="key">{key}</div>
          <div class="grid">{boxes}</div><div class="team">{("، " if lang == "ar" else ", ").join(REPORT["team"][lang])} · {"إشراف: " if lang == "ar" else "Supervisor: "}{SUPERVISOR[lang]}</div><div class="foot"><span>{S["foot"]}</span><span dir="ltr">{S["files"]}</span></div></div>''')
    doc = (f'<!DOCTYPE html><html><head><meta charset="utf-8"><title>Sanabel summary</title>'
           f'<style>{SUMMARY_CSS.replace("%FONT%", FONT)}</style></head><body>' + "".join(pages) + "</body></html>")
    p = BUILD / "summary.html"
    p.write_text(doc, encoding="utf-8")
    pdf(p, OUT / "Sanabel_Summary.pdf")
    # one PNG per language for messaging apps
    for i, lang in enumerate(("ar", "en")):
        single = BUILD / f"summary_{lang}.html"
        single.write_text(doc.replace("".join(pages), pages[i]), encoding="utf-8")
        subprocess.run([str(EDGE), "--headless=new", "--disable-gpu", f"--user-data-dir={BUILD / 'edge-profile'}",
                        "--hide-scrollbars", "--force-device-scale-factor=2", "--window-size=794,1120",
                        "--virtual-time-budget=5000", f"--screenshot={OUT / f'Sanabel_Summary_{lang.upper()}.png'}",
                        single.as_uri()], check=True, timeout=180, capture_output=True)
        print(f"  site/downloads/Sanabel_Summary_{lang.upper()}.png")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    BUILD.mkdir(parents=True, exist_ok=True)
    F = figs()
    which = set(sys.argv[1:]) or {"paper", "report", "summary"}
    if "paper" in which:
        build_paper(F)
    if "report" in which:
        build_report(F, "en")
        build_report(F, "ar")
    if "summary" in which:
        build_summary(F)


if __name__ == "__main__":
    main()
