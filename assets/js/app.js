// Sanabel results page. Renders every number from window.SANABEL_DATA (data/results.js).
(function () {
  "use strict";
  const D = window.SANABEL_DATA || {};
  const I = window.SANABEL_I18N;
  // published figures with their reference number (see SANABEL_REFS); not run outputs
  const ECON = [
    { v: { ar: "13.2 مليون طن", en: "13.2 Mt" }, k: "e_imp", ref: 1 },
    { v: { ar: "≈ 979 مليون $", en: "≈ US$979M" }, k: "e_rust", ref: 3 },
    { v: { ar: "≈ 2.9 مليار $", en: "≈ US$2.9B" }, k: "e_all", ref: 4 },
    { v: { ar: "10–40%", en: "10–40%" }, k: "e_eg", ref: 5 },
  ];
  const qp = new URLSearchParams(location.search).get("lang");
  let lang = (qp === "ar" || qp === "en") ? qp : localStorage.getItem("sanabel_lang") || ((navigator.language || "").startsWith("ar") ? "ar" : "en");
  const $ = (s) => document.querySelector(s);
  const nf = (x, d = 0) => (x == null || isNaN(x)) ? "–" :
    Number(x).toLocaleString(lang === "ar" ? "ar-EG-u-nu-latn" : "en-US", { maximumFractionDigits: d, minimumFractionDigits: d });
  const t = (k) => (I[lang][k] ?? I.en[k] ?? k);

  // ---------------------------------------------------------------- derived numbers
  const A = D.audit_d0 || {};
  const S = (D.sensitivity || {}).by_threshold || {};
  const s0 = S["0"] || {};
  const pub = (s0.published || []).filter((p) => p.source !== "S8");
  const s1test = (pub.find((p) => p.source === "S1" && p.split === "test") || {}).leaked_pct;
  const nLic = (D.sources || []).filter((s) => s.redistributable === true).length;
  const nLicAll = (D.sources || []).filter((s) => s.id !== "S0").length;
  const vars = () => ({ total: nf(D.total_files), dup_pct: nf(A.dup_pct, 1), naive_leak: nf(s0.naive_leak_pct, 1) });
  const fill = (s) => s.replace(/\{(\w+)\}/g, (_, k) => (vars()[k] ?? `{${k}}`));

  // ---------------------------------------------------------------- tooltip
  const tip = $("#tip");
  function showTip(e, html) { tip.innerHTML = html; tip.classList.add("on"); moveTip(e); }
  function moveTip(e) { const x = Math.min(e.clientX + 14, innerWidth - 290); tip.style.left = x + "px"; tip.style.top = (e.clientY + 14) + "px"; }
  function hideTip() { tip.classList.remove("on"); }

  // ---------------------------------------------------------------- charts
  const NS = "http://www.w3.org/2000/svg";
  const PHONE = matchMedia("(max-width: 600px)").matches;
  function el(name, attrs, parent) {
    const n = document.createElementNS(NS, name);
    for (const k in attrs) n.setAttribute(k, attrs[k]);
    if (parent) parent.appendChild(n);
    return n;
  }
  // horizontal bars, one series. rows: [{label, value, tip}] ; unit '%' or ''
  function hbar(rows, { max = null, unit = "%" } = {}) {
    const W = PHONE ? 360 : 760, rowH = PHONE ? 44 : 30, padL = PHONE ? 6 : 150, padR = PHONE ? 56 : 70, H = rows.length * rowH + 24;
    const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, role: "img" });
    const mx = max ?? Math.max(...rows.map((r) => r.value)) * 1.05;
    const x = (v) => padL + (W - padL - padR) * (v / mx);
    for (let g = 0; g <= 4; g++) {
      const gv = mx * g / 4, gx = x(gv);
      el("line", { x1: gx, x2: gx, y1: 0, y2: H - 20, class: g ? "grid" : "base" }, svg);
      el("text", { x: gx, y: H - 4, "text-anchor": PHONE && !g ? "start" : "middle" }, svg).textContent = nf(gv, 0) + unit;
    }
    rows.forEach((r, i) => {
      const y = i * rowH + 6, w = Math.max(0, x(r.value) - padL), h = PHONE ? 18 : rowH - 12;
      el("text", PHONE ? { x: padL, y: y + 8 } : { x: padL - 8, y: y + h / 2 + 4, "text-anchor": "end" }, svg).textContent = r.label;
      const by = PHONE ? y + 14 : y;
      el("path", { d: roundedBar(padL, by, w, h, 4), fill: "var(--series-1)" }, svg);
      el("text", { x: padL + w + 6, y: by + h / 2 + 4, class: "val" }, svg).textContent = nf(r.value, unit === "%" ? 1 : 0) + unit;
      const hit = el("rect", { x: 0, y: y - 4, width: W, height: rowH, class: "hit" }, svg);
      hit.addEventListener("mousemove", (e) => showTip(e, r.tip || `${r.label}: ${nf(r.value, 1)}${unit}`));
      hit.addEventListener("mouseleave", hideTip);
    });
    return svg;
  }
  function roundedBar(x, y, w, h, r) {             // square at the baseline, rounded at the data end
    r = Math.min(r, w, h / 2);
    return `M${x},${y} H${x + w - r} Q${x + w},${y} ${x + w},${y + r} V${y + h - r} Q${x + w},${y + h} ${x + w - r},${y + h} H${x} Z`;
  }
  function heatmap(names, M) {
    const dark = matchMedia("(prefers-color-scheme: dark)").matches;
    const n = names.length, c = 54, pad = 44, W = pad + n * c + 4, H = pad + n * c + 4;
    const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, role: "img" });
    const off = M.flatMap((r, i) => r.filter((_, j) => j !== i));
    const mx = Math.max(1, ...off);
    const ramp = ["var(--seq-100)", "var(--seq-250)", "var(--seq-400)", "var(--seq-550)", "var(--seq-700)"];
    names.forEach((nm, i) => {
      el("text", { x: pad + i * c + c / 2, y: pad - 10, "text-anchor": "middle" }, svg).textContent = nm;
      el("text", { x: pad - 8, y: pad + i * c + c / 2 + 4, "text-anchor": "end" }, svg).textContent = nm;
    });
    M.forEach((row, i) => row.forEach((v, j) => {
      const diag = i === j;
      const lvl = diag ? -1 : (v === 0 ? -2 : Math.min(4, Math.floor(4 * Math.sqrt(v / mx) + 0.0001)));
      const fill = diag ? "var(--surface)" : (lvl === -2 ? "var(--page)" : ramp[lvl]);
      const r = el("rect", { x: pad + j * c + 1, y: pad + i * c + 1, width: c - 2, height: c - 2, rx: 3, fill,
        stroke: diag ? "var(--axis)" : "none" }, svg);
      const tx = el("text", { x: pad + j * c + c / 2, y: pad + i * c + c / 2 + 4, "text-anchor": "middle",
        style: `fill:${(!diag && lvl >= 3) ? (dark ? "#0b0b0b" : "#fff") : "var(--ink)"};font-size:11px` }, svg);
      tx.textContent = v ? nf(v) : "";
      const msg = diag ? `${names[i]}: ${nf(v)}` : `${names[i]} ∩ ${names[j]}: ${nf(v)}`;
      [r, tx].forEach((n) => { n.addEventListener("mousemove", (e) => showTip(e, msg)); n.addEventListener("mouseleave", hideTip); });
    }));
    return svg;
  }
  function figure(id, titleKey, subKey, svg, tableRows, headers, source) {
    const f = document.getElementById(id);
    if (!f) return;
    f.innerHTML = "";
    const cap = document.createElement("figcaption"); cap.textContent = fill(t(titleKey)); f.appendChild(cap);
    const sub = document.createElement("div"); sub.className = "sub"; sub.textContent = fill(t(subKey)); f.appendChild(sub);
    const box = document.createElement("div"); box.className = "chart"; box.appendChild(svg); f.appendChild(box);
    const tw = document.createElement("div"); tw.className = "table-wrap"; tw.hidden = true;
    tw.appendChild(table(headers, tableRows)); f.appendChild(tw);
    const foot = document.createElement("div"); foot.className = "foot";
    const src = document.createElement("span"); src.textContent = source || ""; foot.appendChild(src);
    const b = document.createElement("button"); b.type = "button"; b.textContent = t("table_view");
    b.onclick = () => { tw.hidden = !tw.hidden; box.hidden = !tw.hidden; b.textContent = tw.hidden ? t("table_view") : t("chart_view"); };
    foot.appendChild(b); f.appendChild(foot);
  }
  function table(headers, rows, numCols) {
    const tb = document.createElement("table"); tb.className = "tbl";
    const tr = document.createElement("tr");
    headers.forEach((h) => { const th = document.createElement("th"); th.textContent = h; tr.appendChild(th); });
    tb.appendChild(tr);
    rows.forEach((r) => {
      const row = document.createElement("tr");
      r.forEach((c, i) => {
        const td = document.createElement("td");
        if (c instanceof Node) td.appendChild(c); else td.textContent = c;
        if (typeof c === "number" || (numCols && numCols.includes(i))) td.className = "num";
        row.appendChild(td);
      });
      tb.appendChild(row);
    });
    return tb;
  }
  function fillTable(id, headers, rows) { const old = document.getElementById(id); if (!old) return; const n = table(headers, rows); n.id = id; old.replaceWith(n); }

  // ---------------------------------------------------------------- sections
  function tiles() {
    const items = [
      [nf(A.dup_pct, 1) + "%", t("t_dup")],
      [nf(s0.naive_leak_pct, 1) + "%", t("t_leak")],
      [nf(s1test, 1) + "%", t("t_pub")],
      [`${nf(nLic)} / ${nf(nLicAll)}`, t("t_lic")],
      [nf(A.conflict_images), t("t_conf")],
    ];
    $("#hero-tiles").innerHTML = items.map(([v, l]) => `<div class="tile"><div class="v">${v}</div><div class="l">${l}</div></div>`).join("");
    $("#econ-tiles").innerHTML = ECON.map((e) => `<div class="tile"><div class="v">${e.v[lang]}</div><div class="l">${t(e.k)}</div><div class="s">[${e.ref}]</div></div>`).join("");
  }
  function charts() {
    const readable = A.readable || 0, unique = A.unique || 0, bad = (D.total_files || 0) - readable;
    const flow = [
      { label: t("flow_unique"), value: unique },
      { label: t("flow_dup"), value: readable - unique },
      { label: t("flow_bad"), value: bad },
    ];
    figure("fig-flow", "f_flow", "f_flow_s", hbar(flow, { unit: "" }), flow.map((r) => [r.label, nf(r.value)]),
      ["", t("th_files")], "ledger.csv.gz · d=0");
    const cross = (A.per_source || []).map((p) => ({ label: p.source, value: p.cross_pct,
      tip: `${p.source}: ${nf(p.cross_pct, 1)}% (${nf(p.readable)})` }));
    figure("fig-cross", "f_cross", "f_cross_s", hbar(cross, { max: 100 }), cross.map((r) => [r.label, nf(r.value, 1) + "%"]),
      [t("th_src"), t("th_cross")], "ledger.csv.gz + pairs.csv · d=0");
    const pr = pub.map((p) => ({ label: `${p.source} ${p.split}`, value: p.leaked_pct, tip: `${p.source} ${p.split}: ${nf(p.leaked_pct, 1)}% (n=${nf(p.n)})` }));
    figure("fig-published", "f_pub", "f_pub_s", hbar(pr, { max: 100 }), pub.map((p) => [`${p.source} ${p.split}`, nf(p.n), nf(p.leaked_pct, 1) + "%"]),
      [t("th_src"), "n", "%"], "dedup_sensitivity.json · d=0 (S8 excluded)");
    if (A.overlap) {
      figure("fig-overlap", "f_ov", "f_ov_s", heatmap(A.overlap_sources, A.overlap),
        A.overlap.map((r, i) => [A.overlap_sources[i], ...r.map((v) => nf(v))]), ["", ...A.overlap_sources], "d=0");
    }
  }
  function tablesAll() {
    const crossBy = Object.fromEntries((A.per_source || []).map((p) => [p.source, p.cross_pct]));
    fillTable("tbl-sources", [t("th_src"), t("th_ref"), t("th_lic"), t("th_files"), t("th_cross"), t("th_redis")],
      (D.sources || []).map((s) => {
        const b = document.createElement("span");
        b.className = "badge " + (s.redistributable === true ? "yes" : s.redistributable === false ? "no" : "na");
        b.textContent = s.license;
        return [s.id, s.ref, b, nf(s.files), crossBy[s.id] != null ? nf(crossBy[s.id], 1) + "%" : "–",
          s.redistributable === true ? "✓" : s.redistributable === false ? "✕" : "?"];
      }));
    const lk = (th, src, sp) => { const p = ((S[th] || {}).published || []).find((q) => q.source === src && q.split === sp); return p ? nf(p.leaked_pct, 1) + "%" : "–"; };
    fillTable("tbl-sens", [t("th_th"), t("th_uniq"), t("th_dup"), t("th_naive"), t("th_s1"), t("th_s2"), t("th_s4")],
      Object.keys(S).map((th) => [th === "0" ? "d = 0" : `d ≤ ${th}`, nf(S[th].unique), nf(S[th].dup_pct, 1) + "%",
        nf(S[th].naive_leak_pct, 1) + "%", lk(th, "S1", "test"), lk(th, "S2", "val"), lk(th, "S4", "test")]));
    const B = D.benchmark;
    if (B) {
      const rows = B.classes.map((c) => [c, ...["train", "val", "test", "ext_test"].map((s) => nf(B.splits[c][s]))]);
      const tot = ["Σ", ...["train", "val", "test", "ext_test"].map((s) => nf(B.classes.reduce((a, c) => a + B.splits[c][s], 0)))];
      fillTable("tbl-bench", [t("th_class"), t("th_train"), t("th_val"), t("th_test"), t("th_ext")], [...rows, tot]);
    }
  }
  // grouped horizontal bars: rows [{label, a, b}] with two named series (legend + hover)
  function hbar2(rows, names, { min = 0, max = 1 } = {}) {
    const longest = Math.max(...rows.map((r) => String(r.label).length));
    const W = PHONE ? 360 : 760, padL = PHONE ? 6 : Math.min(300, Math.max(120, 14 + longest * 6.6)), padR = PHONE ? 46 : 60, bh = 11, gap = 2, head = PHONE ? 18 : 0, rowH = head + 2 * bh + gap + 14, top = PHONE ? 46 : 28;
    const H = top + rows.length * rowH + 22;
    const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, role: "img" });
    const x = (v) => padL + (W - padL - padR) * ((v - min) / (max - min));
    const legX = PHONE ? [padL, padL] : [padL, padL + 18 + names[0].length * 7 + 28];          // legend: stacked on a phone
    [["var(--series-1)", names[0]], ["var(--series-2)", names[1]]].forEach(([c, n], k) => {
      const ly = PHONE ? 4 + k * 18 : 6;
      el("rect", { x: legX[k], y: ly, width: 12, height: 12, rx: 3, fill: c }, svg);
      el("text", { x: legX[k] + 18, y: ly + 10 }, svg).textContent = n;
    });
    for (let g = 0; g <= 4; g++) {
      const gv = min + (max - min) * g / 4, gx = x(gv);
      el("line", { x1: gx, x2: gx, y1: top - 4, y2: H - 20, class: g ? "grid" : "base" }, svg);
      el("text", { x: gx, y: H - 4, "text-anchor": PHONE && !g ? "start" : "middle" }, svg).textContent = nf(gv, 2);
    }
    rows.forEach((r, i) => {
      const y = top + i * rowH;
      el("text", PHONE ? { x: padL, y: y + 10 } : { x: padL - 8, y: y + bh + 4, "text-anchor": "end" }, svg).textContent = r.label;
      [[r.a, "var(--series-1)", 0], [r.b, "var(--series-2)", 1]].forEach(([v, c, k]) => {
        if (v == null) return;
        const yy = y + head + k * (bh + gap), w = Math.max(0, x(v) - padL);
        el("path", { d: roundedBar(padL, yy, w, bh, 4), fill: c }, svg);
        el("text", { x: padL + w + 5, y: yy + bh - 1, class: "val", style: "font-size:11px" }, svg).textContent = nf(v, 3);
      });
      const hit = el("rect", { x: 0, y: y - 4, width: W, height: rowH, class: "hit" }, svg);
      hit.addEventListener("mousemove", (e) => showTip(e, `<b>${r.label}</b><br>${names[0]}: ${nf(r.a, 3)}<br>${names[1]}: ${r.b == null ? "–" : nf(r.b, 3)}`));
      hit.addEventListener("mouseleave", hideTip);
    });
    return svg;
  }
  // two-series line chart with direct end labels; series [{name, color, pts:[[x,y],...]}]
  function lines(series, { xlab = "", ylab = "", ymin = 0.7, ymax = 0.95, xmax = 100 } = {}) {
    const W = 760, H = 320, L = 56, R = 110, T = 14, B = 40;
    const svg = el("svg", { viewBox: `0 0 ${W} ${H}`, role: "img" });
    const x = (v) => L + (W - L - R) * v / xmax, y = (v) => T + (H - T - B) * (1 - (v - ymin) / (ymax - ymin));
    for (let g = 0; g <= 5; g++) {
      const gv = ymin + (ymax - ymin) * g / 5;
      el("line", { x1: L, x2: W - R, y1: y(gv), y2: y(gv), class: g ? "grid" : "base" }, svg);
      el("text", { x: L - 6, y: y(gv) + 4, "text-anchor": "end" }, svg).textContent = nf(gv, 2);
    }
    for (let g = 0; g <= 5; g++) {
      const gv = xmax * g / 5;
      el("text", { x: x(gv), y: H - B + 16, "text-anchor": "middle" }, svg).textContent = nf(gv, 0) + "%";
    }
    el("text", { x: (L + W - R) / 2, y: H - 4, "text-anchor": "middle" }, svg).textContent = xlab;
    series.forEach((s) => {
      el("path", { d: s.pts.map((p, i) => `${i ? "L" : "M"}${x(p[0])},${y(p[1])}`).join(""), fill: "none",
        stroke: s.color, "stroke-width": 2 }, svg);
      s.pts.forEach((p) => {
        const c = el("circle", { cx: x(p[0]), cy: y(p[1]), r: 4, fill: s.color, stroke: "var(--surface)", "stroke-width": 2 }, svg);
        const hit = el("circle", { cx: x(p[0]), cy: y(p[1]), r: 11, class: "hit" }, svg);
        hit.addEventListener("mousemove", (e) => showTip(e, `<b>${s.name}</b><br>${nf(p[0], 1)}% → macro-F1 ${nf(p[1], 3)}${p[2] != null ? `<br>τ = ${p[2]}` : ""}`));
        hit.addEventListener("mouseleave", hideTip);
      });
      const last = s.pts[s.pts.length - 1];
      el("text", { x: x(last[0]) + 8, y: y(last[1]) + 4, class: "val" }, svg).textContent = s.name;
    });
    return svg;
  }
  function results() {
    const box = $("#results-body");
    if (!D.results_ci) { box.innerHTML = `<div class="pending">${t("res_pending")}</div>`; return; }
    box.innerHTML = "";
    const num = (v) => (v === "" || v == null || isNaN(+v)) ? null : +v;
    const R = Object.fromEntries(D.results_ci.map((r) => [r.exp, r]));
    const NAME = { E10: "MobileNetV4-S", E09: "MobileNetV4-S + KD", E08: "MobileNetV4-M", E07: "MobileNetV4-M + KD",
      E01: "EfficientNetV2-S", E05: "DINOv2-B", E06: "DINOv2-L",
      E22: "EfficientNet-B0 + KD (robust)", E23: "EfficientNetV2-S + KD (robust)" };
    const sers = [t("s_internal"), t("s_ext")];
    const mk = (id) => { const f = document.createElement("figure"); f.className = "card"; f.id = id; box.appendChild(f); return id; };
    // 1. size
    const size = ["E10", "E09", "E08", "E07", "E22", "E01", "E23", "E05", "E06"].filter((e) => R[e]).map((e) => ({
      label: `${NAME[e]} · ${nf(num(R[e].params_m), 1)}M`, a: num(R[e].test_f1), b: num(R[e].ext_test_f1), e }));
    figure(mk("fig-res-size"), "r_size", "r_size_s", hbar2(size, sers, { min: 0.6, max: 1.0 }),
      size.map((r) => [r.e, r.label, nf(r.a, 3) + ` [${R[r.e].test_f1_ci}]`, nf(r.b, 3) + ` [${R[r.e].ext_test_f1_ci}]`]),
      ["exp", "model", sers[0], sers[1]], `results_ci.csv · ${D.results_dir || "posthoc"}`);
    // 1b. robustness: batch-1 student vs robust batch-2 student
    const C = Object.fromEntries((D.corruptions || []).map((c) => [c.exp, c]));
    if (C.E07 && C.E22) {
      const kinds = ["clean_test_f1", "blur", "jpeg_q15", "dark", "lowres_64", "noise", "motion", "lowcontrast"];
      const rows = kinds.map((k) => ({ label: t("k_" + k), a: num(C.E07[k]), b: num(C.E22[k]) }));
      const nm = [t("r_rob_a"), t("r_rob_b")];
      figure(mk("fig-res-rob"), "r_rob", "r_rob_s", hbar2(rows, nm, { min: 0.4, max: 1.0 }),
        rows.map((r) => [r.label, r.a == null ? "–" : nf(r.a, 3), nf(r.b, 3)]), ["", nm[0], nm[1]],
        `corruptions.csv · ${D.results_dir || "posthoc"} · E07 vs E22`);
    }
    // 2. inflation
    const inf = (D.findings || {}).inflation;
    if (inf) {
      const rows = [
        { label: t("r_naive_rep"), value: 100 * inf.naive_reported_test_f1 },
        { label: t("r_naive_ext"), value: 100 * inf.naive_unseen_source_f1 },
        { label: t("r_clean_rep"), value: 100 * inf.clean_test_f1 },
        { label: t("r_clean_ext"), value: 100 * inf.clean_unseen_source_f1 }];
      figure(mk("fig-res-infl"), "r_infl", "r_infl_s", hbar(rows, { max: 100, unit: "" }),
        rows.map((r) => [r.label, nf(r.value / 100, 3)]), ["", "macro-F1"], "findings.json · E11 vs E01");
    }
    // 3. cascade
    if (D.cascade) {
      const pts = (s) => D.cascade.filter((c) => c.split === s).map((c) => [num(c.expert_calls_pct), num(c.macro_f1), c.threshold]);
      figure(mk("fig-res-casc"), "r_casc", "r_casc_s",
        lines([{ name: sers[0], color: "var(--series-1)", pts: pts("test") }, { name: sers[1], color: "var(--series-2)", pts: pts("ext_test") }],
          { xlab: t("r_casc_x"), ymin: 0.75, ymax: 0.95 }),
        D.cascade.map((c) => [c.split, c.threshold, c.expert_calls_pct + "%", c.macro_f1]), ["split", "τ", t("r_casc_x"), "macro-F1"],
        `cascade.csv · ${D.results_dir === "posthoc_b2" ? "E22" : "E07"} → E06`);
    }
    // 4. data efficiency
    const de = ((D.findings || {}).data_efficiency || []);
    if (de.length) {
      const rows = de.map((d) => ({ label: `${nf(d.train_images)} (${nf(100 * d.train_frac)}%)`, a: d.test_f1, b: d.ext_test_f1 }));
      figure(mk("fig-res-eff"), "r_eff", "r_eff_s", hbar2(rows, sers, { min: 0.4, max: 1.0 }),
        rows.map((r) => [r.label, nf(r.a, 3), nf(r.b, 3)]), [t("th_train"), sers[0], sers[1]], "findings.json · E15–E17, E01");
    }
    // 5. batch 3: 18 sources, held-out countries (results/posthoc_v2)
    const V = D.v2;
    if (V) {
      const NM = { S11: "WFD2020 · Russia", S12: "YELLOW-RUST-19 · Turkey", S13: "Kaggle S13", S14: "Kaggle S14",
        S15: "Kaggle S15", S16: "John Innes · UK", S17: "WDID · China", S18: "DAE-Mask · China", S19: "Bangladesh" };
      const prov = V.provenance.map((r) => ({ label: NM[r.source] || r.source, value: num(r.copies_of_earlier_pct), n: r.readable }))
        .sort((x, y) => y.value - x.value);
      figure(mk("fig-v2-prov"), "r_v2prov", "r_v2prov_s", hbar(prov, { max: 100 }),
        prov.map((r) => [r.label, nf(r.n), nf(r.value, 1) + "%"]), ["", "images", "%"], "provenance_v2.csv · results/posthoc_v2");
      const B = Object.fromEntries(V.by_source.map((r) => [r.exp + "|" + r.set, r]));
      const sets = [["test", "c_int"], ["ext_test", "c_s10"], ["ext2:S12", "c_tr"], ["ext2:S19", "c_bd"]];
      const drows = [];
      for (const [old, nw, g] of [["X06", "E26", "g_exp"], ["X22", "E28", "g_lite"]])
        for (const [s, k] of sets)
          if (B[old + "|" + s] && B[nw + "|" + s])
            drows.push({ label: `${t(g)} · ${t(k)}`, a: num(B[old + "|" + s].macro_f1), b: num(B[nw + "|" + s].macro_f1),
              ca: B[old + "|" + s].f1_ci, cb: B[nw + "|" + s].f1_ci, o: old, n: nw, s });
      const nmv = [t("s_v1"), t("s_v2")];
      const P = Object.fromEntries(V.mcnemar.map((m) => [m.a + "|" + m.b + "|" + m.set, m]));
      figure(mk("fig-v2-data"), "r_v2data", "r_v2data_s", hbar2(drows, nmv, { min: 0.4, max: 1.0 }),
        drows.map((r) => { const m = P[r.n + "|" + r.o + "|" + r.s]; return [r.label, `${nf(r.a, 3)} [${r.ca}]`, `${nf(r.b, 3)} [${r.cb}]`, m ? m.p_value : "–"]; }),
        ["", nmv[0], nmv[1], "McNemar p"], "ext2_by_source.csv · v1_vs_v2_mcnemar.csv · E06→E26, E22→E28");
      const S = (e) => Object.fromEntries(V.severity.filter((r) => r.exp === e).map((r) => [r.level, num(r.recall)]));
      const s1 = S("X06"), s2 = S("E26");
      const lv = ["0", "R", "MR", "MRMS", "MS", "S"].filter((l) => l in s1);
      const srows = lv.map((l) => ({ label: l, a: s1[l], b: s2[l] }));
      const nms = [`${t("g_exp")} · ${t("s_v1")}`, `${t("g_exp")} · ${t("s_v2")}`];
      figure(mk("fig-v2-sev"), "r_v2sev", "r_v2sev_s", hbar2(srows, nms, { min: 0, max: 1.0 }),
        V.severity.filter((r) => ["X06", "E26", "X22", "E28"].includes(r.exp)).map((r) => [r.exp, r.level, nf(r.n), nf(num(r.recall), 3)]),
        ["exp", "level", "n", "recall"], "severity_s12.csv · results/posthoc_v2");
    }
    const rows = D.results_ci.map((r) => [r.exp, r.model, r.params_m + "M", r.test_f1 ? `${r.test_f1} [${r.test_f1_ci}]` : "–",
      r.ext_test_f1 ? `${r.ext_test_f1} [${r.ext_test_f1_ci}]` : "–", r.test_ece || "–", r.bs1_ms || "–"]);
    const w = document.createElement("div"); w.className = "table-wrap card res-tbl";
    w.appendChild(table(["exp", "model", "params", "test macro-F1 [95% CI]", "external macro-F1 [95% CI]", "ECE", "ms/img (T4)"], rows));
    box.appendChild(w);
  }
  function refs() {
    $("#refs-list").innerHTML = window.SANABEL_REFS.map(([txt, url]) => `<li>${txt} <a href="${url}" target="_blank" rel="noopener">${url}</a></li>`).join("");
  }
  function applyLang() {
    document.documentElement.lang = lang;
    document.documentElement.dir = lang === "ar" ? "rtl" : "ltr";
    document.querySelectorAll("[data-i18n]").forEach((n) => { n.textContent = fill(t(n.dataset.i18n)); });
    document.querySelectorAll("[data-i18n-html]").forEach((n) => { n.innerHTML = fill(t(n.dataset.i18nHtml)); });
    $("#lang").textContent = t("lang_btn");
    document.title = lang === "ar" ? "سنابل · تدقيق داتا أمراض القمح" : "Sanabel · Auditing wheat-disease data";
    $("#built").textContent = D.built || "–";
    tiles(); charts(); tablesAll(); results(); refs();
  }
  $("#lang").addEventListener("click", () => { lang = lang === "ar" ? "en" : "ar"; localStorage.setItem("sanabel_lang", lang); applyLang(); });
  applyLang();
})();
