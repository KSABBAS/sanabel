// Sanabel-Lite: on-device wheat disease diagnosis (ONNX Runtime Web, no server, no upload).
import * as ort from "../ort/ort.wasm.bundle.min.js";

ort.env.wasm.wasmPaths = {                 // explicit files: .js glue (served with a JS MIME type everywhere) + .wasm
  mjs: new URL("../ort/ort-wasm-simd-threaded.js", import.meta.url).href,
  wasm: new URL("../ort/ort-wasm-simd-threaded.wasm", import.meta.url).href,
};
ort.env.wasm.numThreads = 1;               // no cross-origin isolation needed

const T = {
  ar: {
    brand: "سنابل لايت", back: "← الصفحة الرئيسية", title: "شخّص ورقة القمح من موبايلك",
    lead: "الموديل الصغير (Sanabel-Lite) شغال جوه المتصفح على جهازك. الصورة ما بتترفعش على أي سيرفر، والديمو بيشتغل من غير إنترنت بعد أول تحميل.",
    pick: "صوّر أو اختار صورة", try: "أو جرّب صورة:", waiting: "الصورة هتتحلل على جهازك، ومفيش أي حاجة بتترفع على الإنترنت.",
    loading: "بيحمّل الموديل…", analyzing: "بيحلل…",
    q_light: "الإضاءة", q_sharp: "الوضوح", q_size: "الدقة",
    q_dark: "الصورة مظلمة، صوّر في ضوء أحسن", q_bright: "الصورة منوّرة زيادة، ابعد عن الشمس المباشرة",
    q_blur: "الصورة مهزوزة أو مش واضحة، قرّب وثبّت الموبايل", q_small: "الصورة صغيرة، قرّب من الورقة", q_good: "كويس",
    conf: "الثقة", top: "الاحتمالات",
    unsure: "الموديل مش متأكد. صوّر الورقة تاني (قريب، وفي ضوء النهار، والورقة مالية الصورة)، ولو فضل مش متأكد، اعرضها على مهندس زراعي.",
    unsure_rust: "النتيجة بين نوعين صدأ متشابهين. صوّر تاني عن قرب، أو اعرضها على مهندس زراعي.",
    quality_note: "الصورة فيها مشكلة جودة، فالنتيجة ممكن تكون أقل دقة.",
    ms: "وقت التحليل على جهازك", placeholder: "ده موديل اختبار مؤقت (مش متدرب على صور حقيقية). الموديل الحقيقي هيتحط هنا أول ما التدريب يخلص.",
    model_info: "الموديل", scope_h: "النطاق والحدود",
    scope: "<ul><li>بيتعرف بس على الفئات اللي اتدرب عليها، ومش بيشخّص أي مرض تاني، ولا نقص العناصر، ولا الحشرات.</li><li>اتدرب على صور منشورة على الإنترنت، ولسه ما اتجربش في حقول مصرية.</li><li><b>الإصابة الخفيفة جدًا ممكن تتفوّت.</b> على صور حقل من تركيا ما اتدربش عليها، الصدأ الأصفر المتوسط والشديد اتكشف بنسبة 97–100%، لكن البدايات الخفيفة اتكشفت بنسبة 42–49% بس. لو شاكك، صوّر الورقة من قريب، أو اسأل مهندس زراعي.</li><li>ده أداة مساعدة، مش بديل عن المهندس الزراعي، ومش بيوصف مبيدات.</li><li>الثقة معايرة (temperature scaling)، ولو أقل من الحد بيقولك إنه مش متأكد بدل ما يخمّن.</li></ul>",
    foot: "سنابل · مشروع تخرج. كل التحليل بيحصل على جهازك."
  },
  en: {
    brand: "Sanabel-Lite", back: "← Home", title: "Diagnose a wheat leaf with your phone",
    lead: "The small model (Sanabel-Lite) runs inside your browser, on your device. The photo is never uploaded, and the demo works offline after the first load.",
    pick: "Take or choose a photo", try: "or try a sample:", waiting: "The image is analysed on your device; nothing is uploaded.",
    loading: "Loading model…", analyzing: "Analysing…",
    q_light: "Lighting", q_sharp: "Sharpness", q_size: "Resolution",
    q_dark: "Too dark: take it in better light", q_bright: "Over-exposed: avoid direct sun", q_blur: "Blurry: move closer and hold still",
    q_small: "Small image: move closer to the leaf", q_good: "good",
    conf: "Confidence", top: "Probabilities",
    unsure: "The model is not sure. Retake the photo (close up, daylight, leaf filling the frame); if it stays unsure, show it to an agronomist.",
    unsure_rust: "The result is between two similar rusts. Retake a close-up, or show it to an agronomist.",
    quality_note: "The photo has a quality issue, so the result may be less accurate.",
    ms: "analysis time on your device", placeholder: "This is a temporary test model (not trained on real images). The real model will be placed here when training finishes.",
    model_info: "Model", scope_h: "Scope and limitations",
    scope: "<ul><li>It recognises only the classes it was trained on: no other diseases, nutrient deficiencies or pests.</li><li>Trained on images published online, and not yet tested in Egyptian fields.</li><li><b>Very mild infections can be missed.</b> On field photos from Turkey that it never saw in training, moderate and severe yellow rust was detected 97–100% of the time, but early, mild cases only 42–49%. If in doubt, take a close-up or ask an agronomist.</li><li>An aid, not a replacement for an agronomist, and it never prescribes pesticides.</li><li>Confidence is calibrated (temperature scaling); below the threshold it says it is unsure instead of guessing.</li></ul>",
    foot: "Sanabel · graduation project. All analysis happens on your device."
  }
};

// disease cards: names, pathogen, short general guidance (no product names or doses)
const INFO = {
  yellow_rust: { ar: ["الصدأ الأصفر (المخطط)", "بثرات صفرا مترتبة في خطوط على طول الورقة. بينتشر بسرعة في الجو البارد الرطب. افحص باقي الحقل، وبلّغ المهندس الزراعي بدري."],
                 en: ["Yellow (stripe) rust", "Yellow pustules in stripes along the leaf; spreads fast in cool, humid weather. Scout the field and tell an agronomist early."],
                 sci: "Puccinia striiformis f. sp. tritici", rust: true },
  leaf_rust:   { ar: ["صدأ الأوراق (البني)", "بثرات بني برتقالي مستديرة ومتفرقة على سطح الورقة. افحص الأوراق العليا، واستشير المهندس الزراعي."],
                 en: ["Leaf (brown) rust", "Round orange-brown pustules scattered on the leaf surface. Check the upper leaves and consult an agronomist."],
                 sci: "Puccinia triticina", rust: true },
  stem_rust:   { ar: ["صدأ الساق (الأسود)", "بثرات بني محمر طويلة على الساق والأوراق، وبتغمق مع الوقت. خطير، فبلّغ المهندس الزراعي فورًا."],
                 en: ["Stem (black) rust", "Elongated reddish-brown pustules on stems and leaves that darken over time. Serious: notify an agronomist promptly."],
                 sci: "Puccinia graminis f. sp. tritici", rust: true },
  septoria:    { ar: ["تبقع الأوراق السبتوري", "بقع بني مستطيلة فيها نقط سودا صغيرة. بيزيد مع المطر والرطوبة."],
                 en: ["Septoria leaf blotch", "Brown elongated lesions with tiny black dots; favoured by rain and humidity."],
                 sci: "Zymoseptoria tritici" },
  powdery_mildew: { ar: ["البياض الدقيقي", "طبقة بيضا شبه البودرة على سطح الورقة. بيزيد مع الزراعة الكثيفة والرطوبة."],
                 en: ["Powdery mildew", "White powdery growth on the leaf surface; favoured by dense stands and humidity."],
                 sci: "Blumeria graminis f. sp. tritici" },
  tan_spot:    { ar: ["التبقع الأسمر", "بقع بني فاتح بيضاوي حواليها هالة صفرا."],
                 en: ["Tan spot", "Oval light-brown lesions with a yellow halo."],
                 sci: "Pyrenophora tritici-repentis" },
  fusarium_head_blight: { ar: ["لفحة السنابل الفيوزارية", "سنيبلات بتبيض قبل أوانها، وأحيانًا لون وردي. ممكن تأثر على جودة الحبوب، فاستشير المهندس الزراعي."],
                 en: ["Fusarium head blight", "Premature bleaching of spikelets, sometimes pinkish; can affect grain quality. Consult an agronomist."],
                 sci: "Fusarium graminearum (complex)" },
  blast:       { ar: ["لفحة القمح (البلاست)", "سنابل بتبيض فجأة فوق نقطة سودا على العنق. مرض خطير، فبلّغ فورًا."],
                 en: ["Wheat blast", "Sudden bleaching of the spike above a dark lesion on the rachis. Serious: report immediately."],
                 sci: "Magnaporthe oryzae (Triticum pathotype)" },
  healthy:     { ar: ["سليم", "مفيش علامات واضحة لأي مرض من الأمراض اللي الموديل بيعرفها. كمّل المتابعة الدورية للحقل."],
                 en: ["Healthy", "No clear signs of the diseases this model knows. Keep scouting regularly."],
                 sci: "" }
};
const SAMPLES = ["yellow_rust", "stem_rust", "septoria", "powdery_mildew", "healthy"];
const THRESH = { conf: 0.60, rustMargin: 0.20 };

let lang = new URLSearchParams(location.search).get("lang") || localStorage.getItem("sanabel_lang") ||
  ((navigator.language || "").startsWith("ar") ? "ar" : "en");
let session = null, meta = null, last = null;
const $ = (s) => document.querySelector(s);
const t = (k) => T[lang][k] ?? T.en[k] ?? k;
const pct = (x) => (100 * x).toLocaleString(lang === "ar" ? "ar-EG-u-nu-latn" : "en-US", { maximumFractionDigits: 1 }) + "%";

function applyLang() {
  document.documentElement.lang = lang; document.documentElement.dir = lang === "ar" ? "rtl" : "ltr";
  document.querySelectorAll("[data-t]").forEach((n) => { n.textContent = t(n.dataset.t); });
  document.querySelectorAll("[data-t-html]").forEach((n) => { n.innerHTML = t(n.dataset.tHtml); });
  $("#lang").textContent = lang === "ar" ? "English" : "العربية";
  $("#sample-list").innerHTML = SAMPLES.map((s) => `<button type="button" data-s="${s}">${(INFO[s] || {})[lang]?.[0] || s}</button>`).join("");
  $("#sample-list").querySelectorAll("button").forEach((b) => b.onclick = () => loadURL(`samples/${b.dataset.s}.jpg`));
  banner();
  if (last) render(last);
}
function banner() {
  const b = $("#model-banner");
  if (!meta) { b.hidden = true; return; }
  b.hidden = false; b.style.borderStyle = meta.placeholder ? "dashed" : "solid";
  b.textContent = (meta.placeholder ? t("placeholder") + " " : "") +
    `${t("model_info")}: ${meta.exp || "Sanabel-Lite"} · ${meta.classes.length} classes · ${meta.img}px` +
    (meta.test_macro_f1 != null ? ` · test macro-F1 ${meta.test_macro_f1.toFixed(3)}` : "") +
    (meta.ext_macro_f1 != null ? ` · external (S10) ${meta.ext_macro_f1.toFixed(3)}` : "");
}
async function loadModel() {
  if (session) return;
  $("#result").innerHTML = `<p class="muted">${t("loading")}</p>`;
  meta = await (await fetch("model/onnx_meta.json")).json();
  session = await ort.InferenceSession.create("model/model.onnx", { executionProviders: ["wasm"] });
  banner();
}

// ---------------------------------------------------------------- image quality (on a 256px grey copy)
function quality(img) {
  const s = 256, c = document.createElement("canvas"); c.width = s; c.height = s;
  const g = c.getContext("2d", { willReadFrequently: true }); g.drawImage(img, 0, 0, s, s);
  const d = g.getImageData(0, 0, s, s).data, gray = new Float32Array(s * s);
  let sum = 0;
  for (let i = 0; i < s * s; i++) { const v = 0.299 * d[4 * i] + 0.587 * d[4 * i + 1] + 0.114 * d[4 * i + 2]; gray[i] = v; sum += v; }
  const mean = sum / (s * s);
  let lsum = 0, lsq = 0, n = 0;                      // variance of the Laplacian = sharpness
  for (let y = 1; y < s - 1; y++) for (let x = 1; x < s - 1; x++) {
    const i = y * s + x, l = 4 * gray[i] - gray[i - 1] - gray[i + 1] - gray[i - s] - gray[i + s];
    lsum += l; lsq += l * l; n++;
  }
  const lap = lsq / n - (lsum / n) ** 2;
  const short = Math.min(img.naturalWidth || img.width, img.naturalHeight || img.height);
  return { mean, lap, short,
    light: mean < 50 ? "q_dark" : mean > 215 ? "q_bright" : "q_good",
    sharp: lap < 40 ? "q_blur" : "q_good",
    size: short < 200 ? "q_small" : "q_good" };
}

// ---------------------------------------------------------------- inference
async function analyse(img) {
  await loadModel();
  $("#result").innerHTML = `<p class="muted">${t("analyzing")}</p>`;
  const cv = $("#preview"), ctx = cv.getContext("2d");
  const r = Math.min(cv.width / img.width, cv.height / img.height);
  ctx.clearRect(0, 0, cv.width, cv.height);
  ctx.drawImage(img, (cv.width - img.width * r) / 2, (cv.height - img.height * r) / 2, img.width * r, img.height * r);
  const q = quality(img);
  const S = meta.img, c = document.createElement("canvas"); c.width = S; c.height = S;
  const g = c.getContext("2d", { willReadFrequently: true }); g.imageSmoothingEnabled = true; g.imageSmoothingQuality = "high";
  g.drawImage(img, 0, 0, S, S);   // squash to SxS = T.Resize((img, img)) used in evaluation
  const px = g.getImageData(0, 0, S, S).data, x = new Float32Array(3 * S * S);
  for (let i = 0; i < S * S; i++) for (let ch = 0; ch < 3; ch++)
    x[ch * S * S + i] = (px[4 * i + ch] / 255 - meta.mean[ch]) / meta.std[ch];
  const t0 = performance.now();
  const out = await session.run({ [meta.input]: new ort.Tensor("float32", x, [1, 3, S, S]) });
  const ms = performance.now() - t0;
  const logits = Array.from(out[meta.output].data), Tm = meta.temperature || 1;
  const z = logits.map((v) => v / Tm), mx = Math.max(...z), e = z.map((v) => Math.exp(v - mx)), se = e.reduce((a, b) => a + b, 0);
  const probs = e.map((v) => v / se).map((p, i) => ({ cls: meta.classes[i], p })).sort((a, b) => b.p - a.p);
  last = { probs, q, ms };
  render(last);
}
function render({ probs, q, ms }) {
  const qrow = (k, v) => `<div class="row"><span>${t(k)}</span><span class="${v === "q_good" ? "ok" : "warn"}">${t(v)}</span></div>`;
  $("#quality").innerHTML = qrow("q_light", q.light) + qrow("q_sharp", q.sharp) + qrow("q_size", q.size);
  const top = probs[0], second = probs[1] || { p: 0, cls: "" };
  const info = INFO[top.cls] || { ar: [top.cls, ""], en: [top.cls, ""], sci: "" };
  const rustPair = (INFO[top.cls] || {}).rust && (INFO[second.cls] || {}).rust && top.p - second.p < THRESH.rustMargin;
  const unsure = top.p < THRESH.conf;
  const badQ = [q.light, q.sharp, q.size].some((v) => v !== "q_good");
  let h = "";
  if (unsure) h += `<div class="unsure">${t("unsure")}</div>`;
  else if (rustPair) h += `<div class="unsure">${t("unsure_rust")}</div>`;
  h += `<p class="res-name">${info[lang][0]}</p>`;
  if (info.sci) h += `<p class="res-sci">${info.sci}</p>`;
  h += `<p><b>${t("conf")}:</b> <bdi dir="ltr">${pct(top.p)}</bdi></p>`;
  h += `<div class="bars"><div class="muted">${t("top")}</div>` + probs.slice(0, 3).map((p) =>
    `<div class="b"><div class="lab"><span>${(INFO[p.cls] || {})[lang]?.[0] || p.cls}</span><span>${pct(p.p)}</span></div>` +
    `<div class="track"><div class="fill" style="width:${(100 * p.p).toFixed(1)}%"></div></div></div>`).join("") + `</div>`;
  if (info[lang][1]) h += `<p class="advice">${info[lang][1]}</p>`;
  if (badQ) h += `<p class="muted">${t("quality_note")}</p>`;
  h += `<p class="timing">${t("ms")}: ${ms.toFixed(0)} ms</p>`;
  $("#result").innerHTML = h;
}
function loadURL(url) {
  const img = new Image();
  img.onload = () => analyse(img).catch(showErr);
  img.onerror = () => showErr(new Error("image load failed: " + url));
  img.src = url;
}
function showErr(e) { $("#result").innerHTML = `<p class="warn">${e.message || e}</p>`; console.error(e); }

$("#file").addEventListener("change", (ev) => {
  const f = ev.target.files[0]; if (!f) return;
  const url = URL.createObjectURL(f); loadURL(url);
});
$("#lang").addEventListener("click", () => { lang = lang === "ar" ? "en" : "ar"; localStorage.setItem("sanabel_lang", lang); applyLang(); });
applyLang();
const auto = new URLSearchParams(location.search).get("sample");
if (auto) loadURL(`samples/${auto}.jpg`);
