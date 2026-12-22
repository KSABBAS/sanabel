"""Text of the project report and the one-page summary (Arabic + English), used by build_docs.py.

Every number here is taken from the paper (paper/sanabel_paper_en.md) and docs/23, 24 and 26, which trace each
figure to a result file. Fill TEAM and SUPERVISOR before sharing.
"""
TEAM = {"ar": ["كريم سعيد حسن", "شهد فتحي إبراهيم", "كريم أحمد سعيد", "محمد هشام عبد المطلب", "هاجر محمد السيد"],
        "en": ["Kareem Saeed Hassan", "Shahd Fathy Ibrahim", "Kareem Ahmed Saeed", "Mohamed Hesham Abdelmottaleb", "Hajar Mohamed El-Sayed"]}
SUPERVISOR = {"ar": "د. أحمد صلاح", "en": "Dr. Ahmed Salah"}

_caps_en = {
    "inflation": "Same model (EfficientNetV2-S), macro-F1. The unseen source (S10) is the same in both rows.",
    "overlap": "Share of each source's images that have an identical or re-encoded copy in another source.",
    "containment": "Share of each new source already present, as exact copies, in earlier sources.",
    "size": "Internal and unseen-source macro-F1 by model size. KD = distilled from DINOv2-L.",
    "expansion": "macro-F1 on two countries never used in training, same recipe before and after the data expansion.",
    "severity": "Yellow-rust detection by severity level, Turkish field photos never used in training.",
}
_caps_ar = {
    "inflation": "النموذج نفسه (EfficientNetV2-S)، بمقياس macro-F1. المصدر الجديد (S10) هو نفسه في الصفين.",
    "overlap": "نسبة صور كل مصدر التي توجد لها نسخة مطابقة أو معاد ضغطها في مصدر آخر.",
    "containment": "نسبة صور كل مصدر جديد الموجودة مسبقًا، كنسخ مطابقة، في المصادر الأقدم.",
    "size": "macro-F1 على الاختبار الداخلي وعلى المصدر الجديد حسب حجم النموذج. KD = تقطير معرفي من DINOv2-L.",
    "expansion": "macro-F1 على دولتين لم يُستخدما في التدريب، بالوصفة نفسها قبل توسيع البيانات وبعده.",
    "severity": "نسبة اكتشاف الصدأ الأصفر حسب درجة الشدة، على صور حقل من تركيا لم يُدرَّب عليها النموذج.",
}

REPORT = {
    "team": TEAM,
    "en": {
        "brand": "Sanabel",
        "title": "How much of wheat disease recognition is real?",
        "subtitle": "An audit of 18 public datasets, a leakage-controlled benchmark, and a 16 MB model that diagnoses wheat diseases offline on a phone.",
        "meta": "Project report · Graduation project, Faculty of Computers and Artificial Intelligence · 2026" + f" · Supervisor: {SUPERVISOR['en']}",
        "caps": _caps_en,
        "sections": [
            {"h": "Summary", "html": """
<p>Published wheat disease classifiers report 95–99% accuracy. We asked how much of that would survive on photos from a source the model has never seen.</p>
<p>Trained and tested the usual way (public images pooled and split at random), a strong model scores <b>0.939</b> macro-F1. On a source it never saw, it scores <b>0.734</b>. We traced most of this gap to duplicated images: <b>66.8%</b> of the public images are copies, and a random split leaves <b>86.8%</b> of test images with a copy in the training set. The score was measuring memory, not diagnosis.</p>
<p>We removed the duplicates, built a benchmark that prevents leakage, trained 29 models from 2.5 M to 304 M parameters, and tested them on held-out sources from four countries. The result is <b>Sanabel</b>: a 4 M-parameter model (16 MB) that recognises eight wheat diseases and healthy leaves, runs offline on a phone, and says when it is not sure.</p>
<div class="key">
<div><b>66.8%</b><span>of public images are duplicates (9 sources, conservative criterion)</span></div>
<div><b>0.939 → 0.734</b><span>random-split score vs. score on an unseen source</span></div>
<div><b>18</b><span>public sources audited, 82,973 files</span></div>
<div><b>29</b><span>training experiments, 2.5 M to 304 M parameters</span></div>
<div><b>+6.7 / +7.6</b><span>points in Turkey / Bangladesh from more diverse data (p &lt; 10⁻⁵)</span></div>
<div><b>16 MB</b><span>offline phone model, 9 classes, 0.876 internal / 0.836 external macro-F1</span></div>
</div>"""},
            {"h": "Why we chose this project", "html": """
<p>Wheat is Egypt's most strategic food crop: the country imported about 13.2 million tonnes in 2025 while producing more than 10 million. Rusts are among the most damaging wheat diseases; stripe (yellow) rust alone is estimated to cost about US$979 million a year worldwide. Early detection in the field is what limits the damage, and a phone is the tool most farmers and extension workers already carry.</p>
<p>A diagnosis tool is only useful if its accuracy holds on photos taken somewhere new. If the reported numbers come from duplicated images, a tool can look excellent in a paper and fail in the field. That is the question this project set out to answer before building anything.</p>
<h3>What is at stake for Egypt</h3>
<table><tr><th>Figure</th><th>What it is</th></tr><tr><td dir="ltr"><b>$3.7B</b></td><td>value of Egypt's wheat imports in 2025, about 13.2 million tonnes</td></tr><tr><td dir="ltr"><b>124B EGP</b></td><td>bread subsidy in the 2025/2026 budget</td></tr><tr><td dir="ltr"><b>10–40%</b></td><td>of yield lost by rust-susceptible cultivars in Egypt in epidemic years</td></tr><tr><td dir="ltr"><b>≈ $28M</b></td><td>value of each 1% of the local harvest at import prices</td></tr></table>
<p><b>A real national problem.</b> Rust spreads fast in cool, humid weather, and acting early is what saves the crop.</p><p><b>A solution within reach.</b> Diagnosis by eye needs an expert, and there is not one in every field. A phone is there, and our app works offline.</p><p><b>An open scientific question.</b> Papers report 95–99% accuracy. Does it hold on new photos? A farmer should not rely on a number nobody has tested. That is what we measured.</p>
<p><small>The US$28 million figure is an illustration: 1% of a harvest of about 10 million tonnes is 100,000 tonnes, at the average 2025 import price (about US$280 per tonne). It shows what is at stake, not what the app saves. Sources: <a href="https://ukragroconsult.com/en/news/egypts-wheat-imports-fell-by-8-in-2025/" target="_blank" rel="noopener">imports</a>, <a href="https://www.worldstopexports.com/wheat-imports-by-country/" target="_blank" rel="noopener">their value</a>, <a href="https://english.ahram.org.eg/News/575108.aspx" target="_blank" rel="noopener">production</a>, <a href="https://edgeconsultancykw.com/egypt-raises-fuel-prices-up-to-19-2-keeps-subsidized-bread-at-20-piasters/" target="_blank" rel="noopener">bread subsidy</a>, <a href="https://journals.ekb.eg/article_234551.html" target="_blank" rel="noopener">rust losses 1</a>, <a href="https://journals.ekb.eg/article_92381.html" target="_blank" rel="noopener">rust losses 2</a>.</small></p>
"""},
            {"h": "What we did", "html": """
<ol class="steps">
<li><b>Collected and audited the public data.</b> Nine public wheat disease datasets (51,155 files). Every image was matched against every other with pixel hashes and perceptual hashes (dHash), duplicates were grouped into clusters, and every file received a recorded decision and reason.</li>
<li><b>Built a leakage-controlled benchmark.</b> Nine classes, 11,039 images. Training, validation and test splits are made by duplicate cluster, so no copy crosses a split. One source that shares almost nothing with the others (S10) is kept as an external test.</li>
<li><b>Trained and compared 29 models</b> on Kaggle GPUs: convolutional and transformer models from 2.5 M to 304 M parameters, frozen-feature probes, knowledge distillation from a large expert into small students, training with phone-camera degradations, and a cascade that sends only uncertain photos to the expert. We also measured the inflation directly by training the same model on a naive random split.</li>
<li><b>Extended the audit to 18 sources and held out four countries.</b> Nine more public sources (82,973 files in total). Sources from Turkey, Bangladesh, Russia and the UK were held out before any result, following a pre-registered protocol, and the same recipes were retrained on the larger data.</li>
<li><b>Turned the result into a product.</b> The best small model runs in an Android app, offline, with a photo-quality check, calibrated confidence and a "not sure" threshold.</li>
</ol>
<p>The pipeline is fully scripted: a Google Colab notebook on CPU acts as the controller, Kaggle provides two T4 GPUs for training, and Google Drive stores data and results. Every job is resumable and logged, and every number in this report traces to a result file. Re-evaluating 13 models from their saved weights reproduced their scores exactly.</p>"""},
            {"h": "Finding 1: reported accuracy was inflated by duplicates", "html": """
<p>Public repositories re-publish the same photos. When images are pooled and split at random, a copy lands in training and the original in test, and the model is rewarded for recognising a picture it has already seen.</p>
{fig:inflation}
<ul>
<li>With a random split the model reports 0.939; on the unseen source it reaches 0.734, a 20.5-point gap. With our clean split the gap is 4.9 points.</li>
<li>The naive split also <b>selects a worse model</b>: on the unseen source, the clean model is right and the naive one wrong on 200 images, against 63 the other way (p &lt; 10⁻⁶).</li>
</ul>"""},
            {"h": "Finding 2: where the copies are", "html": """
{fig:overlap}
<ul>
<li>Seven of nine datasets share more than 94% of their images with other datasets. The test split published with the largest source is 77.5% contained in its own training split.</li>
<li>3,208 images carry contradictory labels across sources, and only three of eight datasets carry a licence that clearly permits redistribution.</li>
<li>In the extension to 18 sources, two documented research collections were found inside Kaggle compilations: 93.5% of WFD2020 (Russia) and all 999 public images of the John Innes Centre set (UK).</li>
</ul>
{fig:containment}"""},
            {"h": "Finding 3: what holds up", "html": """
{fig:size}
<ul>
<li>On the clean benchmark, internal accuracy saturates at about 20 M parameters (EfficientNetV2-S 0.902, DINOv2-B 0.909, DINOv2-L 0.904; differences not significant).</li>
<li>Accuracy on the unseen source keeps rising with size: 0.853, 0.877, 0.921 (p &lt; 10⁻⁵). Internal tests alone would have hidden this.</li>
<li>Knowledge distillation transfers much of the large model's generalisation to small students (+2.2 and +6.0 points on the unseen source). Adding phone-camera degradations during distillation makes the small model as robust at low resolution as the 304 M expert.</li>
</ul>"""},
            {"h": "Finding 4: more diverse data, unseen countries", "html": """
{fig:expansion}
<ul>
<li>The expert trained on the expanded data improves by 6.7 points in Turkey and 7.6 in Bangladesh (p &lt; 10⁻⁵), with no change on the original tests.</li>
<li>The small model does not benefit from the data alone; it improves only when its teacher is trained on it (p &lt; 10⁻⁶ in Turkey). The data reaches the phone through the teacher.</li>
<li>Not every model benefits: EfficientNetV2-S gained 11 points in Turkey but lost 3.6 on the original external test. We report both.</li>
</ul>"""},
            {"h": "Focus: yellow rust", "html": """
<p>Yellow rust is the most damaging wheat disease in Egypt and Sanabel's strongest class (96% detection on the internal test, 85% on the external source). The Turkish field collection is the only available set with severity levels, so we used it to measure what overall accuracy hides.</p>
{fig:severity}
<p>Every model detects moderate and severe infection 97–100% of the time. Early, mild infection, when intervention helps most, is mostly missed: more diverse data raised detection of very mild infection from 26% to 61% for the expert, at the cost of more false alarms on healthy leaves (specificity 0.987 → 0.843). For the phone model the figures are 42–49%. This is the main open limitation, and the app states it.</p>"""},
            {"h": "Real examples", "html": """
<p>Images the model never saw in training, drawn at random with a fixed seed and no hand-picking, shown with what the phone model said, right or wrong. Only images whose licence allows redistribution are used.</p>
{gallery}"""},
            {"h": "The product: Sanabel", "html": """
<p>An Android app that runs the small model on the device. No server, no upload, no internet after installation.</p>
{shots}
<table>
<tr><th>Model</th><td>EfficientNet-B0 distilled from DINOv2-L (trained on the expanded data); 4.0 M parameters; 16 MB ONNX</td></tr>
<tr><th>Classes</th><td>yellow rust, leaf rust, stem rust, powdery mildew, septoria, tan spot, wheat blast, Fusarium head blight, healthy</td></tr>
<tr><th>Accuracy</th><td>macro-F1 0.876 internal test, 0.836 unseen source (S10); 0.655 Turkey, 0.839 Bangladesh</td></tr>
<tr><th>Safety</th><td>photo-quality check (light, sharpness, resolution); calibrated confidence; "not sure, retake" below 60%; a separate warning when two rusts are close; no pesticide prescriptions</td></tr>
<tr><th>Languages</th><td>Arabic and English; scientific names; general advice per disease</td></tr>
<tr><th>Privacy</th><td>the photo never leaves the phone; scan history is stored on the phone only</td></tr>
</table>
<p class="note">The app is built and tested automatically on every change (GitHub Actions): an Android emulator runs the model and checks that its outputs match the Python reference on the same images.</p>"""},
            {"h": "Contributions", "html": """
<h3>For research</h3>
<ul>
<li>To our knowledge, the first published audit of duplication and leakage in wheat disease data, with a decision and a reason for every image.</li>
<li>A nine-class leakage-controlled benchmark with an independent external source, and held-out test sources from four countries.</li>
<li>Evidence that internal tests hide differences between models that appear only on new sources, and that distillation carries generalisation to small models.</li>
<li>A protocol that applies to any crop: remove duplicates across sources, split by duplicate cluster, test on an unseen source, report both numbers.</li>
</ul>
<h3>For farmers and extension workers</h3>
<ul>
<li>Diagnosis from a photo, offline and in Arabic, on the phones they already have.</li>
<li>Accuracy measured on countries the model has never seen, not on copies of its training data.</li>
<li>Honest behaviour: it says when it is not sure, and it points to an agronomist instead of prescribing.</li>
</ul>"""},
            {"h": "Limitations and next steps", "html": """
<ul>
<li><b>Egyptian field validation.</b> No source is confirmed to come from Egypt. The most important next step is a test on 100–200 field photos from Egyptian farms, with an extension service or a research institute.</li>
<li><b>False alarms in a new country.</b> On healthy leaves from Bangladesh the phone model flagged 31% as diseased, a third of them with confidence above 90%. A confidence that is calibrated on the training sources is not automatically calibrated elsewhere; local field data would fix this.</li>
<li><b>Early infection.</b> Mild yellow rust is mostly missed. More field images with severity labels are the clearest route to improve it.</li>
<li><b>Coverage.</b> Septoria, tan spot and Fusarium head blight come from a single source each and have no external test. Loose smut is excluded: only 227 unique images remain after removing duplicates.</li>
<li><b>Licences.</b> Part of the training data is GPL-3.0, so the code and the released model weights are offered under GPL-3.0.</li>
</ul>"""},
            {"h": "Deliverables", "html": """
<table>
<tr><th>Research paper</th><td>Sanabel_Paper.pdf: full method, results and reproducibility appendix</td></tr>
<tr><th>Results website</th><td>index.html (story) and results.html (all tables and figures), Arabic and English</td></tr>
<tr><th>Android app</th><td>sanabel.apk, offline</td></tr>
<tr><th>Code</th><td>audit, packaging, training kernel, analysis, app and build scripts, with a log entry for every run</td></tr>
<tr><th>Data</th><td>audit ledger, benchmark index and redistributable images (planned release with a DOI)</td></tr>
</table>"""},
        ],
    },
    "ar": {
        "brand": "سنابل",
        "title": "كم من دقة تشخيص أمراض القمح حقيقي؟",
        "subtitle": "تدقيق 18 مجموعة بيانات عامة، ومعيار تقييم يمنع التسريب، ونموذج حجمه 16 ميجابايت يشخّص أمراض القمح على الهاتف دون إنترنت.",
        "meta": "تقرير المشروع · مشروع تخرج، كلية الحاسبات والذكاء الاصطناعي · 2026" + f" · إشراف: {SUPERVISOR['ar']}",
        "caps": _caps_ar,
        "sections": [
            {"h": "الملخص", "html": """
<p>تعلن نماذج تشخيص أمراض القمح المنشورة دقة بين 95 و99%. سألنا: كم من هذه الدقة يبقى عندما يرى النموذج صورًا من مصدر لم يره من قبل؟</p>
<p>بالطريقة المعتادة (جمع الصور العامة وتقسيمها عشوائيًا) يحقق نموذج قوي <b>0.939</b> بمقياس macro-F1. وعلى مصدر لم يره يحقق <b>0.734</b>. وجدنا أن معظم هذه الفجوة سببه الصور المكررة: <b>66.8%</b> من الصور العامة نسخ، والتقسيم العشوائي يترك <b>86.8%</b> من صور الاختبار ولها نسخة في التدريب. أي أن الرقم كان يقيس الذاكرة، لا التشخيص.</p>
<p>أزلنا التكرار، وبنينا معيار تقييم يمنع التسريب، ودرّبنا 29 نموذجًا من 2.5 إلى 304 ملايين معامل، واختبرناها على مصادر محجوزة من أربع دول. والنتيجة <b>«سنابل»</b>: نموذج من 4 ملايين معامل (16 ميجابايت) يتعرف على ثمانية أمراض للقمح وعلى الورقة السليمة، ويعمل على الهاتف دون إنترنت، ويقول عندما لا يكون متأكدًا.</p>
<div class="key">
<div><b>66.8%</b><span>من الصور العامة نسخ مكررة (9 مصادر، بالمعيار المتحفظ)</span></div>
<div><b class="ltr">0.939 → 0.734</b><span>نتيجة التقسيم العشوائي مقابل النتيجة على مصدر جديد</span></div>
<div><b>18</b><span>مصدرًا عامًا دُقّق، 82,973 ملفًا</span></div>
<div><b>29</b><span>تجربة تدريب، من 2.5 إلى 304 ملايين معامل</span></div>
<div><b class="ltr">+6.7 / +7.6</b><span>نقطة في تركيا / بنجلاديش من بيانات أكثر تنوعًا (p &lt; 10⁻⁵)</span></div>
<div><b>16 MB</b><span>نموذج للهاتف دون إنترنت، 9 فئات، 0.876 داخليًا و0.836 خارجيًا</span></div>
</div>"""},
            {"h": "لماذا اخترنا هذا المشروع؟", "html": """
<p>القمح أهم محصول غذائي استراتيجي في مصر: استوردت مصر نحو 13.2 مليون طن في 2025، بينما يتجاوز إنتاجها المحلي 10 ملايين طن. والأصداء من أخطر أمراض القمح، ويُقدَّر أن الصدأ الأصفر وحده يكلّف العالم نحو 979 مليون دولار سنويًا. والاكتشاف المبكر في الحقل هو ما يحد من الخسارة، والهاتف هو الأداة التي يحملها المزارع والمرشد الزراعي بالفعل.</p>
<p>لكن أداة التشخيص لا تنفع إلا إذا صمدت دقتها على صور من مكان جديد. وإذا كانت الأرقام المعلنة ناتجة عن صور مكررة، فقد تبدو الأداة ممتازة في الورقة البحثية وتفشل في الحقل. هذا هو السؤال الذي بدأنا به قبل بناء أي شيء.</p>
<h3>ما الذي على المحك في مصر؟</h3>
<table><tr><th>الرقم</th><th>معناه</th></tr><tr><td dir="ltr"><b>$3.7B</b></td><td>قيمة واردات مصر من القمح في 2025، نحو 13.2 مليون طن</td></tr><tr><td dir="ltr"><b>124B EGP</b></td><td>دعم الخبز في موازنة 2025/2026</td></tr><tr><td dir="ltr"><b>10–40%</b></td><td>من المحصول خسرتها الأصناف الحساسة للصدأ في مصر في سنوات الوباء</td></tr><tr><td dir="ltr"><b>≈ $28M</b></td><td>قيمة كل 1% من المحصول المحلي بأسعار الاستيراد</td></tr></table>
<p><b>مشكلة وطنية حقيقية.</b> الصدأ ينتشر بسرعة في الجو البارد الرطب، والتدخل المبكر هو ما ينقذ المحصول.</p><p><b>الحل في متناول اليد.</b> التشخيص بالعين يحتاج خبيرًا، والخبير ليس في كل حقل. الموبايل موجود، وتطبيقنا يعمل دون إنترنت.</p><p><b>وسؤال علمي مفتوح.</b> الأبحاث تعلن دقة 95–99%. هل تصمد على صور جديدة؟ لا يصح أن يعتمد مزارع على رقم لم يُختبر. هذا ما قسناه.</p>
<p><small>تقدير الـ 28 مليون دولار حساب توضيحي: 1% من إنتاج نحو 10 ملايين طن = 100 ألف طن، بمتوسط سعر استيراد 2025 (نحو 280 دولارًا للطن). يوضح حجم ما على المحك، ولا يعني أن التطبيق يوفره. المصادر: <a href="https://ukragroconsult.com/en/news/egypts-wheat-imports-fell-by-8-in-2025/" target="_blank" rel="noopener">الواردات</a>، <a href="https://www.worldstopexports.com/wheat-imports-by-country/" target="_blank" rel="noopener">قيمتها</a>، <a href="https://english.ahram.org.eg/News/575108.aspx" target="_blank" rel="noopener">الإنتاج</a>، <a href="https://edgeconsultancykw.com/egypt-raises-fuel-prices-up-to-19-2-keeps-subsidized-bread-at-20-piasters/" target="_blank" rel="noopener">دعم الخبز</a>، <a href="https://journals.ekb.eg/article_234551.html" target="_blank" rel="noopener">خسائر الصدأ 1</a>، <a href="https://journals.ekb.eg/article_92381.html" target="_blank" rel="noopener">خسائر الصدأ 2</a>.</small></p>
"""},
            {"h": "ماذا فعلنا؟", "html": """
<ol class="steps">
<li><b>جمعنا البيانات العامة ودققناها.</b> تسع مجموعات بيانات عامة لأمراض القمح (51,155 ملفًا). طابقنا كل صورة بكل صورة أخرى ببصمة البكسلات وببصمة إدراكية (dHash)، وجمعنا النسخ في مجموعات، وسجلنا لكل ملف قرارًا وسببًا.</li>
<li><b>بنينا معيار تقييم يمنع التسريب.</b> تسع فئات، و11,039 صورة. التقسيم إلى تدريب وتحقق واختبار يتم حسب مجموعات التكرار، فلا تعبر أي نسخة بين الأقسام. واحتفظنا بمصدر لا يشارك الآخرين تقريبًا (S10) كاختبار خارجي.</li>
<li><b>درّبنا وقارنّا 29 نموذجًا</b> على معالجات Kaggle: نماذج التفافية وTransformer من 2.5 إلى 304 ملايين معامل، واختبارات بالميزات المجمدة، والتقطير المعرفي من نموذج خبير كبير إلى نماذج صغيرة، والتدريب مع تشويهات تحاكي كاميرا الهاتف، ونظام متتالٍ يرسل الصور غير المؤكدة فقط إلى الخبير. وقِسنا التضخيم مباشرة بتدريب النموذج نفسه على تقسيم عشوائي.</li>
<li><b>وسّعنا التدقيق إلى 18 مصدرًا وحجزنا أربع دول.</b> تسعة مصادر إضافية (82,973 ملفًا إجمالًا). حجزنا مصادر من تركيا وبنجلاديش وروسيا وبريطانيا قبل رؤية أي نتيجة، وفق بروتوكول مسجل مسبقًا، ثم أعدنا تدريب الوصفات نفسها على البيانات الأكبر.</li>
<li><b>حوّلنا النتيجة إلى منتج.</b> أفضل نموذج صغير يعمل في تطبيق أندرويد دون إنترنت، مع فحص لجودة الصورة، وثقة معايرة، وحد «غير متأكد».</li>
</ol>
<p>خط العمل مؤتمت بالكامل: دفتر Google Colab على المعالج المركزي يتحكم في سير العمل، وKaggle يوفر معالجين رسوميين T4 للتدريب، وGoogle Drive يخزن البيانات والنتائج. كل مهمة قابلة للاستئناف ومسجلة، وكل رقم في هذا التقرير يعود إلى ملف نتائج. وعندما أعدنا تقييم 13 نموذجًا من أوزانها المحفوظة، جاءت النتائج مطابقة تمامًا.</p>"""},
            {"h": "الاكتشاف الأول: الدقة المعلنة متضخمة بسبب التكرار", "html": """
<p>المواقع العامة تعيد نشر الصور نفسها. وعند جمع الصور وتقسيمها عشوائيًا، تقع النسخة في التدريب والأصل في الاختبار، فيُكافأ النموذج على تذكّر صورة رآها.</p>
{fig:inflation}
<ul>
<li>بالتقسيم العشوائي يسجل النموذج 0.939، وعلى المصدر الجديد 0.734، بفارق 20.5 نقطة. وبتقسيمنا النظيف يصبح الفارق 4.9 نقاط.</li>
<li>والتقسيم العشوائي <b>يختار نموذجًا أسوأ</b> أيضًا: على المصدر الجديد، أصاب النموذج النظيف وأخطأ العشوائي في 200 صورة، مقابل 63 في الاتجاه المعاكس (p &lt; 10⁻⁶).</li>
</ul>"""},
            {"h": "الاكتشاف الثاني: أين توجد النسخ؟", "html": """
{fig:overlap}
<ul>
<li>سبع من تسع مجموعات بيانات تتشارك أكثر من 94% من صورها مع مجموعات أخرى. ومجموعة الاختبار المنشورة مع أكبر مصدر موجود 77.5% منها داخل مجموعة التدريب الخاصة به.</li>
<li>3,208 صور تحمل تصنيفات متناقضة بين المصادر، وثلاث فقط من ثماني مجموعات تحمل ترخيصًا يسمح صراحة بإعادة النشر.</li>
<li>وعند التوسع إلى 18 مصدرًا، وجدنا مجموعتين بحثيتين موثقتين داخل تجميعات Kaggle: 93.5% من WFD2020 (روسيا)، وكل الصور العامة لمجموعة مركز John Innes (بريطانيا) البالغة 999 صورة.</li>
</ul>
{fig:containment}"""},
            {"h": "الاكتشاف الثالث: ما الذي يصمد؟", "html": """
{fig:size}
<ul>
<li>على المعيار النظيف، تتشبع الدقة الداخلية عند نحو 20 مليون معامل (EfficientNetV2-S ‏0.902، وDINOv2-B ‏0.909، وDINOv2-L ‏0.904، والفروق غير دالة إحصائيًا).</li>
<li>لكن الدقة على المصدر الجديد تستمر في الارتفاع مع الحجم: 0.853 ثم 0.877 ثم 0.921 (p &lt; 10⁻⁵). الاختبار الداخلي وحده كان سيخفي ذلك.</li>
<li>التقطير المعرفي ينقل جزءًا كبيرًا من قدرة النموذج الكبير على التعميم إلى النماذج الصغيرة (+2.2 و+6.0 نقطة على المصدر الجديد). وإضافة تشويهات كاميرا الهاتف أثناء التقطير تجعل النموذج الصغير يصمد أمام الصور منخفضة الدقة بقدر صمود النموذج الخبير ذي الـ304 ملايين معامل.</li>
</ul>"""},
            {"h": "الاكتشاف الرابع: بيانات أكثر تنوعًا، ودول لم يرها النموذج", "html": """
{fig:expansion}
<ul>
<li>تحسّن النموذج الخبير المدرَّب على البيانات الموسعة بمقدار 6.7 نقاط في تركيا و7.6 في بنجلاديش (p &lt; 10⁻⁵)، دون أي تغيير في الاختبارات الأصلية.</li>
<li>النموذج الصغير لا يستفيد من البيانات وحدها، بل يتحسن فقط عندما يتدرب معلّمه عليها (p &lt; 10⁻⁶ في تركيا). أي أن البيانات تصل إلى الهاتف عبر المعلّم.</li>
<li>ليس كل نموذج يستفيد: EfficientNetV2-S كسب 11 نقطة في تركيا لكنه خسر 3.6 نقاط على الاختبار الخارجي الأصلي. ونذكر الأمرين معًا.</li>
</ul>"""},
            {"h": "التركيز: الصدأ الأصفر", "html": """
<p>الصدأ الأصفر أخطر أمراض القمح في مصر، وهو أقوى فئة لدى «سنابل» (اكتشاف 96% على الاختبار الداخلي، و85% على المصدر الخارجي). ومجموعة صور الحقل من تركيا هي الوحيدة المتاحة التي تحمل درجات الشدة، فاستخدمناها لقياس ما تخفيه الدقة الإجمالية.</p>
{fig:severity}
<p>كل النماذج تكتشف الإصابة المتوسطة والشديدة بنسبة 97–100%. أما الإصابة الخفيفة في بدايتها، وهي اللحظة التي يكون فيها التدخل أنفع، فيفوت أغلبها: البيانات الأكثر تنوعًا رفعت اكتشاف الإصابة الخفيفة جدًا من 26% إلى 61% لدى النموذج الخبير، مقابل زيادة الإنذارات الكاذبة على الأوراق السليمة (النوعية من 0.987 إلى 0.843). وفي نموذج الهاتف النسبة 42–49%. هذا هو أهم حد مفتوح، والتطبيق يذكره صراحة.</p>"""},
            {"h": "أمثلة حقيقية", "html": """
<p>صور لم يرها النموذج أثناء التدريب، اختيرت عشوائيًا ببذرة ثابتة ودون انتقاء يدوي، ومعها ما قاله نموذج الهاتف، صوابًا كان أو خطأ. استخدمنا فقط صورًا يسمح ترخيصها بإعادة النشر.</p>
{gallery}"""},
            {"h": "المنتج: سنابل", "html": """
<p>تطبيق أندرويد يشغّل النموذج الصغير على الجهاز نفسه. لا خادم، ولا رفع للصور، ولا حاجة للإنترنت بعد التثبيت.</p>
{shots}
<table>
<tr><th>النموذج</th><td>EfficientNet-B0 مُقطَّر من DINOv2-L (مدرَّب على البيانات الموسعة)؛ 4.0 ملايين معامل؛ 16 ميجابايت بصيغة ONNX</td></tr>
<tr><th>الفئات</th><td>الصدأ الأصفر، صدأ الأوراق، صدأ الساق، البياض الدقيقي، تبقع السبتوريا، التبقع الأسمر، لفحة القمح (البلاست)، لفحة السنابل الفيوزارية، سليم</td></tr>
<tr><th>الدقة</th><td>macro-F1 ‏0.876 على الاختبار الداخلي، و0.836 على المصدر الجديد (S10)؛ و0.655 في تركيا، و0.839 في بنجلاديش</td></tr>
<tr><th>الأمان</th><td>فحص جودة الصورة (الإضاءة، الوضوح، الدقة)؛ ثقة معايرة؛ «غير متأكد، صوّر مرة أخرى» تحت 60%؛ تنبيه خاص عند تقارب نوعين من الصدأ؛ لا يصف مبيدات</td></tr>
<tr><th>اللغات</th><td>العربية والإنجليزية؛ الأسماء العلمية؛ نصيحة عامة لكل مرض</td></tr>
<tr><th>الخصوصية</th><td>الصورة لا تغادر الهاتف؛ وسجل الفحوصات محفوظ على الهاتف فقط</td></tr>
</table>
<p class="note">يُبنى التطبيق ويُختبر تلقائيًا مع كل تعديل (GitHub Actions): يشغّل محاكي أندرويد النموذج ويتأكد أن مخرجاته تطابق مرجع Python على الصور نفسها.</p>"""},
            {"h": "ماذا يقدّم المشروع؟", "html": """
<h3>للبحث العلمي</h3>
<ul>
<li>أول تدقيق منشور، على حد علمنا، لتكرار الصور وتسريبها في بيانات أمراض القمح، مع قرار وسبب لكل صورة.</li>
<li>معيار تقييم بتسع فئات يمنع التسريب، ومعه مصدر خارجي مستقل، ومصادر اختبار محجوزة من أربع دول.</li>
<li>دليل على أن الاختبار الداخلي يخفي فروقًا بين النماذج لا تظهر إلا على مصادر جديدة، وأن التقطير ينقل القدرة على التعميم إلى النماذج الصغيرة.</li>
<li>بروتوكول ينطبق على أي محصول: إزالة التكرار عبر المصادر، والتقسيم حسب مجموعات التكرار، والاختبار على مصدر لم يُرَ، والإبلاغ عن الرقمين معًا.</li>
</ul>
<h3>للمزارع والمرشد الزراعي</h3>
<ul>
<li>تشخيص من صورة، دون إنترنت وبالعربية، على الهواتف الموجودة بالفعل.</li>
<li>دقة مقاسة على دول لم يرها النموذج، لا على نسخ من بيانات تدريبه.</li>
<li>سلوك أمين: يقول عندما لا يكون متأكدًا، ويحيل إلى المهندس الزراعي بدلًا من وصف العلاج.</li>
</ul>"""},
            {"h": "الحدود والخطوات التالية", "html": """
<ul>
<li><b>الاختبار في الحقول المصرية.</b> لا يوجد مصدر مؤكد أنه من مصر. أهم خطوة تالية هي اختبار على 100–200 صورة من حقول مصرية، بالتعاون مع جهة إرشاد زراعي أو مركز بحثي.</li>
<li><b>الإنذارات الكاذبة في دولة جديدة.</b> على الأوراق السليمة من بنجلاديش، صنّف نموذج الهاتف 31% منها كمريضة، وثلثها بثقة أعلى من 90%. الثقة المعايرة على مصادر التدريب ليست بالضرورة معايرة في مكان آخر، والبيانات الحقلية المحلية هي العلاج.</li>
<li><b>الإصابة المبكرة.</b> أغلب الصدأ الأصفر الخفيف يفوت النموذج. والطريق الأوضح لتحسينه هو مزيد من صور الحقل المصنفة حسب الشدة.</li>
<li><b>التغطية.</b> السبتوريا والتبقع الأسمر ولفحة السنابل الفيوزارية يأتي كل منها من مصدر واحد، ولا يوجد لها اختبار خارجي. والتفحم السائب مستبعد: بقيت منه 227 صورة فريدة فقط بعد إزالة التكرار.</li>
<li><b>التراخيص.</b> جزء من بيانات التدريب بترخيص GPL-3.0، ولذلك ننشر الكود وأوزان النموذج بالترخيص نفسه.</li>
</ul>"""},
            {"h": "المخرجات", "html": """
<table>
<tr><th>الورقة البحثية</th><td>Sanabel_Paper.pdf: المنهجية الكاملة والنتائج وملحق إعادة الإنتاج</td></tr>
<tr><th>موقع النتائج</th><td>index.html (القصة) وresults.html (كل الجداول والرسوم)، بالعربية والإنجليزية</td></tr>
<tr><th>تطبيق أندرويد</th><td>sanabel.apk، يعمل دون إنترنت</td></tr>
<tr><th>الكود</th><td>التدقيق والتجهيز ونواة التدريب والتحليل والتطبيق وسكربتات البناء، مع سجل لكل تشغيل</td></tr>
<tr><th>البيانات</th><td>سجل التدقيق وفهرس المعيار والصور المسموح بإعادة نشرها (إصدار مخطط له مع DOI)</td></tr>
</table>"""},
        ],
    },
}

SUMMARY = {
    "ar": {
        "brand": "سنابل", "tag": "مشروع تخرج · علوم الحاسب والذكاء الاصطناعي · 2026",
        "h1": "بالطريقة المعتادة يحقق نموذج تشخيص أمراض القمح 0.94. وعلى صور من مصدر لم يره، يحقق 0.73.",
        "lead": "دقّقنا 18 مجموعة بيانات عامة، ووجدنا أن معظم الفجوة سببه صور مكررة موجودة في التدريب والاختبار معًا. بنينا معيار تقييم خاليًا منها، واختبرنا 29 نموذجًا على أربع دول لم تُستخدم في التدريب، وحوّلنا النتيجة إلى تطبيق يشخّص 9 حالات للقمح على الهاتف دون إنترنت.",
        "key": [["66.8%", "من الصور العامة نسخ مكررة"], ["86.8%", "من صور الاختبار لها نسخة في التدريب عند التقسيم العشوائي"],
                ["+7.6", "نقطة في بنجلاديش من بيانات أكثر تنوعًا"], ["16 MB", "نموذج الهاتف، 9 فئات، دون إنترنت"]],
        "boxes": [
            ["الدقة المعلنة كانت تقيس الذاكرة، لا التشخيص", "inflation", "", True],
            ["أين توجد النسخ؟", "overlap", ""],
            ["بيانات أكثر تنوعًا، ودول لم يرها النموذج", "expansion", ""],
            ["الصدأ الأصفر: الإصابة المبكرة هي التحدي", "severity", ""],
            ["التطبيق", None, "<ul><li>9 حالات: الصدأ الأصفر، وصدأ الأوراق، وصدأ الساق، والبياض الدقيقي، والسبتوريا، والتبقع الأسمر، والبلاست، ولفحة السنابل الفيوزارية، والورقة السليمة.</li><li>يعمل على الهاتف دون إنترنت، والصورة لا تغادر الجهاز.</li><li>يفحص جودة الصورة، ويعطي ثقة معايرة، ويقول «غير متأكد» بدلًا من التخمين.</li><li>بالعربية والإنجليزية، مع الاسم العلمي ونصيحة عامة، ودون وصف مبيدات.</li><li>macro-F1 ‏0.876 داخليًا و0.836 على مصدر جديد.</li></ul>"],
        ],
        "foot": "كل رقم محسوب من ملفات النتائج. التفاصيل في الورقة البحثية وتقرير المشروع.",
        "files": "Sanabel_Paper.pdf · Sanabel_Report_AR.pdf · sanabel.apk",
    },
    "en": {
        "brand": "Sanabel", "tag": "Graduation project · Computer Science & AI · 2026",
        "h1": "Trained the usual way, a wheat disease model scores 0.94. On photos from a source it has never seen, it scores 0.73.",
        "lead": "We audited 18 public datasets and found that most of the gap comes from duplicated images that sit in both training and test sets. We built a benchmark without them, tested 29 models on four countries held out from training, and turned the result into an app that diagnoses 9 wheat conditions offline on a phone.",
        "key": [["66.8%", "of public images are duplicates"], ["86.8%", "of test images have a copy in training under a random split"],
                ["+7.6", "points in Bangladesh from more diverse data"], ["16 MB", "phone model, 9 classes, offline"]],
        "boxes": [
            ["Reported accuracy was measuring memory, not diagnosis", "inflation", "", True],
            ["Where the copies are", "overlap", ""],
            ["More diverse data, unseen countries", "expansion", ""],
            ["Yellow rust: early infection is the challenge", "severity", ""],
            ["The app", None, "<ul><li>9 conditions: yellow, leaf and stem rust, powdery mildew, septoria, tan spot, wheat blast, Fusarium head blight, and healthy.</li><li>Runs offline on the phone; the photo never leaves the device.</li><li>Checks photo quality, gives a calibrated confidence, and says 'not sure' instead of guessing.</li><li>Arabic and English, with scientific names and general advice; never prescribes pesticides.</li><li>macro-F1 0.876 internal, 0.836 on an unseen source.</li></ul>"],
        ],
        "foot": "Every number is computed from the result files. Details in the paper and the project report.",
        "files": "Sanabel_Paper.pdf · Sanabel_Report_EN.pdf · sanabel.apk",
    },
}
