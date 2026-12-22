"""Key figures as bilingual SVG, built from the result files (never typed by hand).

Used by the landing page (site/assets/js/figs.js), the paper PDF, the project report and the one-page summary.
Style: thin rounded bars, recessive grid, legend for 2+ series, text in ink colours (dataviz rules, docs/12).

    python scripts/figures.py            # reads G:/My Drive/Sanabel/results, writes site/assets/js/figs.js + share/figs/
"""
import csv
import json
from html import escape
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
RES = Path("G:/My Drive/Sanabel/results")
INK, INK2, GRID, AXIS = "#191919", "#5f5f5a", "#e7e5df", "#c2c2c2"
C1, C2 = "#257de0", "#f47230"          # validated categorical pair (site palette)
FONT = "Cairo, 'Segoe UI', system-ui, sans-serif"


def rows(p):
    with open(p, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def T(ar, en):
    return {"ar": ar, "en": en}


class SVG:
    def __init__(self, w, h):
        self.w, self.h, self.parts = w, h, []

    def add(self, s):
        self.parts.append(s)

    def text(self, x, y, s, size=13, anchor="start", color=INK, weight=400, rtl=False):
        d = ""
        if rtl:   # anchor is given in visual (LTR) terms; in RTL text, start/end are swapped
            d = ' direction="rtl" unicode-bidi="embed"'
            anchor = {"start": "end", "end": "start"}.get(anchor, anchor)
        self.add(f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" text-anchor="{anchor}" fill="{color}" '
                 f'font-weight="{weight}"{d}>{escape(str(s))}</text>')

    def bar(self, x0, y, x1, h, color, r=4):          # square at the baseline (x0), rounded at the data end (x1)
        sgn = 1 if x1 >= x0 else -1
        w = abs(x1 - x0)
        r = min(r, w, h / 2)
        sw = 1 if sgn > 0 else 0
        self.add(f'<path d="M{x0:.1f},{y:.1f} h{sgn * (w - r):.1f} a{r},{r} 0 0 {sw} {sgn * r},{r} v{h - 2 * r:.1f} '
                 f'a{r},{r} 0 0 {sw} {-sgn * r},{r} h{-sgn * (w - r):.1f} z" fill="{color}"/>')

    def val(self, xb, xv, y, s, size=12, weight=600):   # value label just past the bar end
        right = xv >= xb
        self.text(xv + (6 if right else -6), y, s, size, "start" if right else "end", INK, weight)

    def out(self):
        return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w} {self.h}" width="100%" '
                f'font-family="{FONT}" direction="ltr" role="img">' + "".join(self.parts) + "</svg>")


def legend(s, x, y, items, lang):
    for i, (label, col) in enumerate(items):
        if lang == "ar":              # right to left: swatch on the right, label to its left
            xx = 744 - i * 230
            s.add(f'<rect x="{xx - 12}" y="{y - 10}" width="12" height="12" rx="3" fill="{col}"/>')
            s.text(xx - 18, y, label, 12.5, "end", INK2, rtl=True)
        else:
            xx = x + i * 230
            s.add(f'<rect x="{xx}" y="{y - 10}" width="12" height="12" rx="3" fill="{col}"/>')
            s.text(xx + 18, y, label, 12.5, color=INK2)


def axis(s, x0, x1, y0, y1, lo, hi, ticks, fmt=lambda v: f"{v:.2f}", mirror=False):
    if mirror:
        X = lambda v: x1 - (v - lo) / (hi - lo) * (x1 - x0)
    else:
        X = lambda v: x0 + (v - lo) / (hi - lo) * (x1 - x0)
    for t in ticks:
        s.add(f'<line x1="{X(t):.1f}" x2="{X(t):.1f}" y1="{y0}" y2="{y1}" stroke="{GRID}" stroke-width="1"/>')
        s.text(X(t), y1 + 16, fmt(t), 11.5, "middle", INK2)
    return X


# ---------------------------------------------------------------------------------------------- figures
PHONE = False


def hbars(lang, groups, series, lo, hi, ticks, fmt, label_w=230, row=40, bar_h=12, gap=3, val_fmt=None,
          legend_items=None, top=24):
    """Generic grouped horizontal bars. groups: [(label, [v1, v2, ...])]. Arabic mirrors the layout."""
    if PHONE:
        return hbars_m(lang, groups, series, lo, hi, ticks, fmt, bar_h=max(bar_h, 14), val_fmt=val_fmt,
                       legend_items=legend_items)
    ar = lang == "ar"
    n = len(series)
    h = top + row * len(groups) + (60 if legend_items else 34)
    s = SVG(760, h)
    x0, x1 = (60, 760 - label_w) if ar else (label_w, 700)
    y_end = top + row * len(groups) - (row - n * (bar_h + gap)) + 4
    X = axis(s, x0, x1, top - 6, y_end, lo, hi, ticks, fmt, mirror=ar)
    base = X(lo)
    for i, (lab, vals) in enumerate(groups):
        y = top + i * row
        block = n * (bar_h + gap) - gap
        s.text(744 if ar else label_w - 12, y + block / 2 + 4.5, lab, 12.5, "end", INK2, rtl=ar)
        for j, v in enumerate(vals):
            yy = y + j * (bar_h + gap)
            s.bar(base, yy, X(v), bar_h, series[j])
            s.val(base, X(v), yy + bar_h - 2, (val_fmt or fmt)(v), 11.5)
    if legend_items:
        legend(s, x0 if not ar else x0, h - 18, legend_items, lang)
    return s.out()


def fig_inflation(f, lang):
    """Dumbbell: internal test vs unseen source, naive random split vs our clean split."""
    inf = f["inflation"]
    ar = lang == "ar"
    L = {"ar": ("تقسيم عشوائي (الطريقة المعتادة)", "تقسيمنا النضيف", "اختبار داخلي", "مصدر جديد ما اتدربش عليه",
                "فرق {g} نقطة"),
         "en": ("Random split (common practice)", "Our leakage-controlled split", "Internal test",
                "Unseen source", "{g}-point gap")}[lang]
    s = SVG(760, 250)
    x0, x1 = (40, 480) if ar else (270, 720)
    X = axis(s, x0, x1, 44, 190, 0.6, 1.0, [0.6, 0.7, 0.8, 0.9, 1.0], mirror=ar)
    lx, anc = (744, "end") if ar else (16, "start")
    data = [(L[0], inf["naive_reported_test_f1"], inf["naive_unseen_source_f1"], inf["naive_gap_pts"]),
            (L[1], inf["clean_test_f1"], inf["clean_unseen_source_f1"], inf["clean_gap_pts"])]
    for i, (lab, a, b, g) in enumerate(data):
        y = 86 + i * 68
        s.text(lx, y + 2, lab, 14, anc, INK, 700, rtl=ar)
        s.text(lx, y + 22, L[4].format(g=f"{g:.1f}"), 12.5, anc, INK2, rtl=ar)
        s.add(f'<line x1="{X(b):.1f}" x2="{X(a):.1f}" y1="{y}" y2="{y}" stroke="{AXIS}" stroke-width="3"/>')
        for v, col in ((a, C1), (b, C2)):
            s.add(f'<circle cx="{X(v):.1f}" cy="{y}" r="8" fill="{col}" stroke="#fff" stroke-width="2"/>')
            s.text(X(v), y - 14, f"{v:.3f}", 12.5, "middle", INK, 700)
    legend(s, x0, 236, [(L[2], C1), (L[3], C2)], lang)
    return s.out()


def fig_overlap(d0, sources, lang):
    """Share of each source's images that also appear in another source (exact or re-encoded copies)."""
    names = {x["id"]: x["ref"].split("/")[-1] for x in sources}
    per = sorted(d0["per_source"], key=lambda r: -r["cross_pct"])
    groups = [(f"{r['source']} · {names.get(r['source'], '')}"[:38], [r["cross_pct"]]) for r in per]
    return hbars(lang, groups, [C1], 0, 100, [0, 25, 50, 75, 100], lambda v: f"{v:.0f}%", label_w=300, row=30,
                 bar_h=16, val_fmt=lambda v: f"{v:.1f}%")


def fig_size(res, lang):
    """Internal vs unseen-source macro-F1 by model size."""
    order = ["E10", "E09", "E08", "E07", "E22", "E01", "E23", "E05", "E06"]
    name = {"E10": "MobileNetV4-S", "E09": "MobileNetV4-S + KD", "E08": "MobileNetV4-M", "E07": "MobileNetV4-M + KD",
            "E22": "EfficientNet-B0 + KD", "E01": "EfficientNetV2-S", "E23": "EffNetV2-S + KD", "E05": "DINOv2-B",
            "E06": "DINOv2-L"}
    R = {r["exp"]: r for r in res}
    L = {"ar": ("اختبار داخلي", "مصدر جديد"), "en": ("Internal test", "Unseen source")}[lang]
    groups = [(f"{name[e]} · {float(R[e]['params_m']):.1f}M", [float(R[e]["test_f1"]), float(R[e]["ext_test_f1"])])
              for e in order]
    return hbars(lang, groups, [C1, C2], 0.6, 1.0, [0.6, 0.7, 0.8, 0.9, 1.0], lambda v: f"{v:.2f}", label_w=250,
                 row=36, bar_h=12, val_fmt=lambda v: f"{v:.3f}", legend_items=[(L[0], C1), (L[1], C2)])


def fig_expansion(by, lang):
    """Same recipe, v1 vs v2 data, on the two held-out countries."""
    B = {(r["exp"], r["set"]): float(r["macro_f1"]) for r in by}
    L = {"ar": ("الخبير", "موديل الموبايل", "تركيا", "بنجلاديش", "داتا v1 (6,921 صورة)", "داتا v2 (12,503 صورة)"),
         "en": ("Expert", "Phone model", "Turkey", "Bangladesh", "v1 data (6,921 images)", "v2 data (12,503 images)")}[lang]
    groups = [(f"{L[0]} · {L[2]}", [B[("X06", "ext2:S12")], B[("E26", "ext2:S12")]]),
              (f"{L[0]} · {L[3]}", [B[("X06", "ext2:S19")], B[("E26", "ext2:S19")]]),
              (f"{L[1]} · {L[2]}", [B[("X22", "ext2:S12")], B[("E28", "ext2:S12")]]),
              (f"{L[1]} · {L[3]}", [B[("X22", "ext2:S19")], B[("E28", "ext2:S19")]])]
    return hbars(lang, groups, [C1, C2], 0.5, 1.0, [0.5, 0.6, 0.7, 0.8, 0.9, 1.0], lambda v: f"{v:.1f}",
                 label_w=210, row=46, bar_h=15, val_fmt=lambda v: f"{v:.3f}", legend_items=[(L[4], C1), (L[5], C2)])


def fig_severity(sev, lang):
    """Yellow-rust detection by severity level (Turkey), expert before/after more data."""
    S = {(r["exp"], r["level"]): float(r["recall"]) for r in sev}
    levels = ["R", "MR", "MRMS", "MS", "S"]
    lab = {"ar": {"R": "R · خفيفة جدًا", "MR": "MR · خفيفة", "MRMS": "MRMS · متوسطة", "MS": "MS · شديدة",
                  "S": "S · شديدة جدًا"},
           "en": {"R": "R · very mild", "MR": "MR · mild", "MRMS": "MRMS · moderate", "MS": "MS · severe",
                  "S": "S · very severe"}}[lang]
    L = {"ar": ("الخبير بداتا v1", "الخبير بداتا v2"), "en": ("Expert, v1 data", "Expert, v2 data")}[lang]
    groups = [(lab[lv], [S[("X06", lv)], S[("E26", lv)]]) for lv in levels]
    return hbars(lang, groups, [C1, C2], 0, 1, [0, 0.25, 0.5, 0.75, 1.0], lambda v: f"{100 * v:.0f}%",
                 label_w=190, row=38, bar_h=13, legend_items=[(L[0], C1), (L[1], C2)])


def fig_containment(prov, lang):
    """18-source extension: share of each new source that was already in earlier sources."""
    nm = {"ar": {"S11": "WFD2020 · روسيا", "S12": "YELLOW-RUST-19 · تركيا", "S13": "Kaggle S13", "S14": "Kaggle S14",
                 "S15": "Kaggle S15", "S16": "John Innes · بريطانيا", "S17": "WDID · الصين", "S18": "DAE-Mask · الصين",
                 "S19": "بنجلاديش"},
          "en": {"S11": "WFD2020 · Russia", "S12": "YELLOW-RUST-19 · Turkey", "S13": "Kaggle S13", "S14": "Kaggle S14",
                 "S15": "Kaggle S15", "S16": "John Innes · UK", "S17": "WDID · China", "S18": "DAE-Mask · China",
                 "S19": "Bangladesh"}}[lang]
    per = sorted(prov, key=lambda r: -float(r["copies_of_earlier_pct"]))
    groups = [(nm[r["source"]], [float(r["copies_of_earlier_pct"])]) for r in per]
    return hbars(lang, groups, [C1], 0, 100, [0, 25, 50, 75, 100], lambda v: f"{v:.0f}%", label_w=230, row=30,
                 bar_h=16, val_fmt=lambda v: f"{v:.1f}%")


# ------------------------------------------------------------------ phone versions (360 wide, labels above bars)
MW = 360


def legend_m(s, y, items, lang):
    """Stacked legend, one item per line."""
    ar = lang == "ar"
    for i, (label, col) in enumerate(items):
        yy = y + i * 22
        if ar:
            s.add(f'<rect x="{MW - 20}" y="{yy - 11}" width="13" height="13" rx="3" fill="{col}"/>')
            s.text(MW - 27, yy, label, 14, "end", INK2, rtl=True)
        else:
            s.add(f'<rect x="8" y="{yy - 11}" width="13" height="13" rx="3" fill="{col}"/>')
            s.text(28, yy, label, 14, color=INK2)


def hbars_m(lang, groups, series, lo, hi, ticks, fmt, bar_h=14, gap=4, val_fmt=None, legend_items=None):
    ar = lang == "ar"
    n = len(series)
    block = n * (bar_h + gap) - gap
    row = 22 + block + 16
    top = 8
    h = top + row * len(groups) + 28 + (len(legend_items) * 22 + 12 if legend_items else 0)
    s = SVG(MW, h)
    x0, x1 = (48, MW - 8) if ar else (8, MW - 48)
    y_end = top + row * len(groups) - 10
    X = axis(s, x0, x1, top, y_end, lo, hi, ticks, fmt, mirror=ar)
    base = X(lo)
    for i, (lab, vals) in enumerate(groups):
        y = top + i * row
        s.text(MW - 8 if ar else 8, y + 16, lab, 14.5, "end" if ar else "start", INK, 600, rtl=ar)
        for j, v in enumerate(vals):
            yy = y + 24 + j * (bar_h + gap)
            s.bar(base, yy, X(v), bar_h, series[j])
            s.val(base, X(v), yy + bar_h - 2, (val_fmt or fmt)(v), 13)
    if legend_items:
        legend_m(s, y_end + 48, legend_items, lang)
    return s.out()


def fig_inflation_m(f, lang):
    inf = f["inflation"]
    ar = lang == "ar"
    L = {"ar": ("تقسيم عشوائي (الطريقة المعتادة)", "تقسيمنا النضيف", "اختبار داخلي", "مصدر جديد لم يُتدرَّب عليه",
                "فرق {g} نقطة"),
         "en": ("Random split (common practice)", "Our leakage-controlled split", "Internal test",
                "Unseen source", "{g}-point gap")}[lang]
    s = SVG(MW, 300)
    x0, x1 = 22, MW - 22
    X = axis(s, x0, x1, 18, 214, 0.6, 1.0, [0.6, 0.7, 0.8, 0.9, 1.0], mirror=ar)
    lx, anc = (MW - 8, "end") if ar else (8, "start")
    data = [(L[0], inf["naive_reported_test_f1"], inf["naive_unseen_source_f1"], inf["naive_gap_pts"]),
            (L[1], inf["clean_test_f1"], inf["clean_unseen_source_f1"], inf["clean_gap_pts"])]
    for i, (lab, a, b, g) in enumerate(data):
        y = 40 + i * 96
        s.text(lx, y, lab, 15, anc, INK, 700, rtl=ar)
        s.text(lx, y + 20, L[4].format(g=f"{g:.1f}"), 13.5, anc, INK2, rtl=ar)
        yl = y + 62
        s.add(f'<line x1="{X(b):.1f}" x2="{X(a):.1f}" y1="{yl}" y2="{yl}" stroke="{AXIS}" stroke-width="3"/>')
        for v, col in ((a, C1), (b, C2)):
            s.add(f'<circle cx="{X(v):.1f}" cy="{yl}" r="9" fill="{col}" stroke="#fff" stroke-width="2"/>')
            s.text(X(v), yl - 15, f"{v:.3f}", 13.5, "middle", INK, 700)
    legend_m(s, 262, [(L[2], C1), (L[3], C2)], lang)
    return s.out()


def build():
    site = (REPO / "site/data/results.js").read_text(encoding="utf-8")
    D = json.loads(site[site.index("=") + 1:].rstrip().rstrip(";"))
    res = rows(RES / "posthoc_b2/results_ci.csv")
    v2 = RES / "posthoc_v2"
    global PHONE
    figs = {}
    for lang in ("ar", "en", "ar_m", "en_m"):
        PHONE = lang.endswith("_m")
        lg = lang[:2]
        figs.setdefault("inflation", {})[lang] = (fig_inflation_m if PHONE else fig_inflation)(D["findings"], lg)
        figs.setdefault("overlap", {})[lang] = fig_overlap(D["audit_d0"], D["sources"], lg)
        figs.setdefault("size", {})[lang] = fig_size(res, lg)
        figs.setdefault("expansion", {})[lang] = fig_expansion(rows(v2 / "ext2_by_source.csv"), lg)
        figs.setdefault("severity", {})[lang] = fig_severity(rows(v2 / "severity_s12.csv"), lg)
        figs.setdefault("containment", {})[lang] = fig_containment(rows(v2 / "provenance_v2.csv"), lg)
    PHONE = False
    for lang in ():
        figs.setdefault("inflation", {})[lang] = fig_inflation(D["findings"], lang)
        figs.setdefault("overlap", {})[lang] = fig_overlap(D["audit_d0"], D["sources"], lang)
        figs.setdefault("size", {})[lang] = fig_size(res, lang)
        figs.setdefault("expansion", {})[lang] = fig_expansion(rows(v2 / "ext2_by_source.csv"), lang)
        figs.setdefault("severity", {})[lang] = fig_severity(rows(v2 / "severity_s12.csv"), lang)
        figs.setdefault("containment", {})[lang] = fig_containment(rows(v2 / "provenance_v2.csv"), lang)
    out = REPO / "site/assets/js/figs.js"
    out.write_text("// generated by scripts/figures.py from the result files; do not edit\nwindow.SANABEL_FIGS = "
                   + json.dumps(figs, ensure_ascii=False) + ";\n", encoding="utf-8")
    d = REPO / "share/figs"
    d.mkdir(parents=True, exist_ok=True)
    for k, v in figs.items():
        for lang, svg in v.items():
            (d / f"{k}.{lang}.svg").write_text(svg, encoding="utf-8")
    print(f"{len(figs)} figures x 2 languages -> {out.relative_to(REPO)}, share/figs/")
    return figs


if __name__ == "__main__":
    build()
