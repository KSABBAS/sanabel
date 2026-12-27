// Landing page: text in Arabic and English, figures from figs.js (generated from the result files).
// Classic script, no fetch: the page also works when opened from a local folder.
(function () {
  const TEAM = { ar: ["كريم سعيد حسن", "شهد فتحي إبراهيم", "كريم أحمد سعيد", "محمد هشام عبد المطلب", "هاجر محمد السيد"],
                 en: ["Kareem Saeed Hassan", "Shahd Fathy Ibrahim", "Kareem Ahmed Saeed", "Mohamed Hesham Abdelmottaleb", "Hajar Mohamed El-Sayed"] };
  const SUPERVISOR = { ar: "د. أحمد صلاح", en: "Dr. Ahmed Salah" };

  const T = {
    ar: {
      brand: "سنابل",
      nav_examples: "أمثلة حقيقية",
      g_h: "أمثلة حقيقية، بالأخطاء",
      g_p: "<p>هذه صور لم يرها النموذج أثناء التدريب، اختيرت <b>عشوائيًا</b> ببذرة ثابتة، دون انتقاء يدوي. ما قاله النموذج معروض كما هو، صوابًا كان أو خطأ. استخدمنا فقط صورًا يسمح ترخيصها بإعادة النشر.</p>",
      g_int: "اختبار داخلي: صور لم تُستخدم في التدريب، من مصادر التدريب نفسها",
      g_bd: "بنجلاديش: دولة لم يُستخدم أي من صورها في التدريب",
      g_swipe: "اسحب لترى المزيد ←",
      g_all: "اعرض الأخطاء فقط", g_errs: "اعرض الكل",
      g_acc: "الدقة الحقيقية للنموذج على كل الصور من هذه المصادر: {a}% داخليًا ({an} صورة)، و{b}% في بنجلاديش ({bn} صورة).",
      g_true: "الحقيقة", g_pred: "النموذج", g_ok: "صحيح", g_bad: "خطأ", g_unsure: "قال: غير متأكد",
      g_credit: "مصادر الصور: kushagra3204/wheat-plant-diseases (CC0)، وfreedomfighter1290/wheat-disease (MIT)، وMendeley Data 5gc7hwydwg من بنجلاديش (CC BY 4.0).",
      names: {yellow_rust: "صدأ أصفر", leaf_rust: "صدأ الأوراق", stem_rust: "صدأ الساق", powdery_mildew: "بياض دقيقي", septoria: "سبتوريا", tan_spot: "تبقع أسمر", blast: "بلاست", fusarium_head_blight: "لفحة فيوزارية", healthy: "سليم"},
      nav_why: "لماذا؟", nav_finding: "الاكتشاف",
      why_h: "لماذا القمح؟ ولماذا مصر؟",
      why_lead: "رغيف الخبز المدعم يصل إلى أكثر من 60 مليون مصري، ومصر من أكبر مستوردي القمح في العالم. كل طن يضيع في الحقل بسبب مرض هو طن نشتريه من الخارج بالعملة الصعبة.",
      why_cards: "<div><b dir=\"ltr\">$3.7B</b><span>قيمة واردات مصر من القمح في 2025، نحو 13.2 مليون طن</span></div><div><b dir=\"ltr\">124B EGP</b><span>دعم الخبز في موازنة 2025/2026</span></div><div><b dir=\"ltr\">10–40%</b><span>من المحصول خسرتها الأصناف الحساسة للصدأ في مصر في سنوات الوباء</span></div><div><b dir=\"ltr\">≈ $28M</b><span>قيمة كل 1% من المحصول المحلي بأسعار الاستيراد</span></div>",
      why_p: "<p><b>مشكلة وطنية حقيقية.</b> الصدأ ينتشر بسرعة في الجو البارد الرطب، والتدخل المبكر هو ما ينقذ المحصول.</p><p><b>الحل في متناول اليد.</b> التشخيص بالعين يحتاج خبيرًا، والخبير ليس في كل حقل. الموبايل موجود، وتطبيقنا يعمل دون إنترنت.</p><p><b>وسؤال علمي مفتوح.</b> الأبحاث تعلن دقة 95–99%. هل تصمد على صور جديدة؟ لا يصح أن يعتمد مزارع على رقم لم يُختبر. هذا ما قسناه.</p>",
      why_note: "تقدير الـ 28 مليون دولار حساب توضيحي: 1% من إنتاج نحو 10 ملايين طن = 100 ألف طن، بمتوسط سعر استيراد 2025 (نحو 280 دولارًا للطن). يوضح حجم ما على المحك، ولا يعني أن التطبيق يوفره. المصادر: <a href=\"https://ukragroconsult.com/en/news/egypts-wheat-imports-fell-by-8-in-2025/\" target=\"_blank\" rel=\"noopener\">الواردات</a>، <a href=\"https://www.worldstopexports.com/wheat-imports-by-country/\" target=\"_blank\" rel=\"noopener\">قيمتها</a>، <a href=\"https://english.ahram.org.eg/News/575108.aspx\" target=\"_blank\" rel=\"noopener\">الإنتاج</a>، <a href=\"https://edgeconsultancykw.com/egypt-raises-fuel-prices-up-to-19-2-keeps-subsidized-bread-at-20-piasters/\" target=\"_blank\" rel=\"noopener\">دعم الخبز</a>، <a href=\"https://journals.ekb.eg/article_234551.html\" target=\"_blank\" rel=\"noopener\">خسائر الصدأ 1</a>، <a href=\"https://journals.ekb.eg/article_92381.html\" target=\"_blank\" rel=\"noopener\">خسائر الصدأ 2</a>.", nav_app: "التطبيق", nav_outputs: "المخرجات", nav_results: "النتائج الكاملة",
      lang: "English",
      kicker: "مشروع تخرج · علوم الحاسب والذكاء الاصطناعي · 2026",
      h1: "بالطريقة المعتادة، يحقق نموذج تشخيص أمراض القمح 0.94. وعلى صور من مصدر لم يرها من قبل، يحقق 0.73.",
      lead: "دقّقنا 18 مجموعة بيانات عامة لأمراض القمح، ووجدنا أن معظم هذه الفجوة سببه صور مكررة: الصورة نفسها موجودة في بيانات التدريب وفي بيانات الاختبار. بنينا معيار تقييم خاليًا منها، وقِسنا ما يصمد فعلًا في أربع دول، وحوّلنا النتيجة إلى «سنابل»: نموذج حجمه 16 ميجابايت يشخّص 9 حالات للقمح على الهاتف دون إنترنت.",
      b_paper: "الورقة البحثية (PDF)", b_app: "تطبيق أندرويد", b_report: "تقرير المشروع", b_code: "الكود على GitHub",
      st: [["66.8%", "من الصور المنشورة نسخ مكررة"], ["86.8%", "من صور الاختبار لها نسخة في التدريب عند التقسيم العشوائي"],
           ["18", "مصدر بيانات عام، 82,973 ملفًا"], ["29", "تجربة تدريب، من 2.5 إلى 304 مليون معامل"],
           ["4", "دول اختبرنا عليها دون تدريب"]],
      s1_h: "الدقة المعلنة كانت تقيس الذاكرة، لا التشخيص",
      s1_p: "<p>معظم الأبحاث والمشاريع تجمع الصور من مواقع عامة، ثم تقسمها عشوائيًا إلى تدريب واختبار. لكن هذه المواقع تعيد نشر الصور نفسها، فتقع النسخة في التدريب والأصل في الاختبار، ويُكافأ النموذج على تذكّر صورة رآها.</p><p>درّبنا النموذج نفسه بطريقتين. بالتقسيم العشوائي سجّل <b>0.939</b>، ثم انخفض إلى <b>0.734</b> على مصدر لم يره، أي بفارق 20.5 نقطة. وعلى تقسيمنا الذي يمنع التسريب، كان الفارق 4.9 نقاط فقط، وكان أداؤه على المصدر الجديد أفضل.</p>",
      s1_cap: "macro-F1 للنموذج نفسه (EfficientNetV2-S) بتقسيمين. المصدر الجديد واحد في الحالتين.",
      s2_h: "أين توجد النسخ؟",
      s2_p: "<p>طابقنا كل صورة بكل صورة أخرى عبر المصادر باستخدام بصمة البكسلات وبصمة إدراكية (dHash). نعتمد في كل الأرقام المعيار الأكثر تحفظًا: النسخ المطابقة أو المعاد ضغطها فقط.</p><ul><li>سبع من تسع مجموعات بيانات تتشارك أكثر من 94% من صورها مع مجموعات أخرى.</li><li>مجموعة الاختبار المنشورة مع أكبر مصدر موجود 77.5% منها داخل مجموعة التدريب الخاصة به.</li><li>3,208 صور تحمل تصنيفات متناقضة بين المصادر.</li></ul>",
      s2_cap: "نسبة صور كل مصدر التي توجد لها نسخة في مصدر آخر (المصادر التسعة الأولى).",
      s2b_p: "<p>ثم وسّعنا التدقيق إلى 18 مصدرًا. فوجدنا مجموعتين بحثيتين موثقتين داخل تجميعات Kaggle كنا ندرّب عليها أصلًا: <b>93.5%</b> من WFD2020 (روسيا)، و<b>كل</b> الصور العامة لمجموعة مركز John Innes (بريطانيا) البالغة 999 صورة. أي أن من يختبر عليهما بعد التدريب على تلك التجميعات يختبر على صور رآها.</p>",
      s2b_cap: "نسبة صور كل مصدر جديد الموجودة مسبقًا في المصادر الأقدم.",
      s3_h: "ما الذي يصمد بعد إزالة التسريب؟",
      s3_p: "<p>على المعيار النظيف، تتشبع الدقة الداخلية عند نحو 20 مليون معامل: لا فرق ذا دلالة بين EfficientNetV2-S وDINOv2-B وDINOv2-L.</p><p>لكن الأداء على المصدر الجديد يستمر في التحسن مع الحجم (0.853 ثم 0.877 ثم 0.921). لذلك نقلنا معرفة النموذج الكبير إلى نموذج صغير بالتقطير المعرفي (knowledge distillation)، مع تشويهات تحاكي كاميرا الهاتف أثناء التدريب. النتيجة نموذج من 4 ملايين معامل يقترب من نقطة التشبع، ويصمد أمام الصور منخفضة الدقة بقدر صمود نموذج أكبر منه بنحو 75 مرة.</p>",
      s3_cap: "macro-F1 على الاختبار الداخلي وعلى المصدر الجديد، مرتبة حسب حجم النموذج. KD = تقطير معرفي من DINOv2-L.",
      s4_h: "بيانات أكثر تنوعًا، ودول لم يرها النموذج",
      s4_p: "<p>حجزنا مصادر من تركيا وبنجلاديش وروسيا وبريطانيا قبل رؤية أي نتيجة، ولم نستخدمها في التدريب. ثم أعدنا تدريب الوصفات نفسها على بيانات أكبر وأكثر تنوعًا (من 6,921 إلى 12,503 صورة).</p><ul><li>تحسّن النموذج الخبير بمقدار 6.7 نقاط في تركيا و7.6 في بنجلاديش (p &lt; 10⁻⁵)، دون أي تغيير في الاختبارات الأصلية.</li><li>النموذج الصغير لم يستفد من البيانات وحدها. استفاد فقط عندما تدرّب معلّمه عليها، أي أن البيانات تصل إلى الهاتف عبر المعلّم.</li></ul>",
      s4_cap: "macro-F1 على صور من دولتين لم يُدرَّب عليهما، بنفس الوصفة قبل توسيع البيانات وبعده.",
      s5_h: "الصدأ الأصفر: المرض الأهم",
      s5_p: "<p>الصدأ الأصفر أخطر أمراض القمح في مصر، وهو أقوى فئة لدى «سنابل». ومجموعة صور الحقل من تركيا هي الوحيدة المتاحة التي تحمل درجات الشدة، فاستخدمناها لقياس ما لا تقيسه الدقة الإجمالية.</p><p>كل النماذج تكتشف الإصابة المتوسطة والشديدة بنسبة 97–100%. لكن الإصابة الخفيفة في بدايتها، وهي اللحظة التي يكون فيها التدخل أنفع، يفوت أغلبها. البيانات الأكثر تنوعًا رفعت اكتشاف الإصابة الخفيفة جدًا من 26% إلى 61%، وما زال هذا أهم حد مفتوح أمامنا.</p>",
      s5_cap: "نسبة اكتشاف الصدأ الأصفر حسب درجة الشدة، على صور حقل من تركيا لم يُدرَّب عليها النموذج.",
      s6_h: "سنابل على الهاتف",
      s6_p: "<p>تطبيق أندرويد يعمل دون إنترنت: يصوّر المستخدم الورقة، فيفحص التطبيق جودة الصورة، ثم يعرض التشخيص بالعربية والإنجليزية مع الاسم العلمي ونسبة ثقة معايرة ونصيحة عامة. وإذا لم يكن النموذج واثقًا، يطلب صورة أوضح بدلًا من التخمين. الصورة لا تغادر الهاتف.</p>",
      specs: ["9 حالات: 8 أمراض وورقة سليمة", "16 ميجابايت، 4 ملايين معامل", "يعمل دون إنترنت ودون خادم", "ثقة معايرة وحد «غير متأكد»", "فحص جودة الصورة قبل التشخيص", "سجل فحوصات محفوظ على الهاتف فقط"],
      b_apk: "تنزيل التطبيق (APK)",
      apk_note: "ملف APK بحجم 49 ميجابايت لهواتف أندرويد الحديثة (64-بت). للتثبيت: افتح الملف على الهاتف واسمح بالتثبيت من هذا المصدر.",
      cls_h: "الحالات التي يتعرف عليها، ونسبة اكتشاف كل منها",
      cls_int: "اختبار داخلي", cls_ext: "مصدر خارجي",
      s7_h: "ماذا يقدّم المشروع؟",
      s7a_h: "للبحث العلمي",
      s7a_p: "<ul><li>أول تدقيق منشور، على حد علمنا، لتكرار الصور وتسريبها في بيانات أمراض القمح، مع سجل قرار وسبب لكل صورة.</li><li>معيار تقييم بتسع فئات يمنع التسريب، ومعه مصدر خارجي مستقل.</li><li>بروتوكول بسيط يمكن تطبيقه على أي محصول: إزالة التكرار عبر المصادر، والتقسيم حسب مجموعات التكرار، والاختبار على مصدر لم يُرَ.</li><li>الكود ونتائج كل تجربة قابلة لإعادة الإنتاج: أعدنا تقييم 13 نموذجًا من أوزانها، فجاءت النتائج مطابقة.</li></ul>",
      s7b_h: "للمزارع والمرشد الزراعي",
      s7b_p: "<ul><li>تشخيص من صورة، دون إنترنت، وبالعربية.</li><li>أرقام مقاسة على دول لم يرها النموذج، لا على نسخ من بيانات التدريب.</li><li>يقول «لست متأكدًا» عندما لا يكون واثقًا، ولا يصف مبيدات.</li><li>الخطوة التالية: اختبار ميداني على صور من حقول مصرية.</li></ul>",
      s8_h: "الحدود",
      s8_p: "<ul><li>لم يُختبر النموذج بعد على صور من حقول مصرية.</li><li>الإصابة الخفيفة في بدايتها يفوت أغلبها.</li><li>بعض الفئات تأتي من مصدر واحد فقط، فلا يوجد لها اختبار خارجي (السبتوريا، والتبقع الأسمر، ولفحة السنابل الفيوزارية).</li><li>على الأوراق السليمة من بنجلاديش، صنّف النموذج 31% منها كمريضة، وأحيانًا بثقة عالية. الإنذار الكاذب على صور من بيئة جديدة مشكلة حقيقية.</li><li>النموذج الصغير أضعف على صدأ الساق في المصدر الخارجي (49%) من النموذج الخبير (81%).</li><li>التفحم السائب مستبعد: بعد إزالة التكرار بقيت 227 صورة فريدة فقط، كلها من التجميعات نفسها.</li></ul>",
      s9_h: "الملفات",
      files: [["downloads/Sanabel_Paper.pdf", "الورقة البحثية (بالإنجليزية)"], ["downloads/Sanabel_Report_AR.pdf", "تقرير المشروع (عربي)"],
              ["downloads/Sanabel_Report_EN.pdf", "تقرير المشروع (إنجليزي)"], ["downloads/Sanabel_Summary.pdf", "ملخص في صفحة واحدة"],
              ["downloads/sanabel.apk", "تطبيق أندرويد"], ["downloads/Sanabel_Audit_Notebook.ipynb", "دفتر لإعادة حساب نتائج التدقيق بنفسك (Kaggle)"], ["downloads/Sanabel_Summary_AR.png", "صورة الملخص (عربي)"], ["downloads/Sanabel_Summary_EN.png", "صورة الملخص (إنجليزي)"], ["downloads/Sanabel_Model.onnx", "النموذج (ONNX)"], ["downloads/Sanabel_Audit_Ledger.csv.gz", "سجل التدقيق لكل صورة"], ["downloads/Sanabel_Benchmark_Split.csv", "تقسيم معيار التقييم"], ["downloads/Sanabel_Source_Code.zip", "الكود المصدري كاملًا: التنظيف والتدريب والتطبيق (ZIP)"], ["results.html", "كل النتائج والجداول"], ["https://github.com/KSABBAS/sanabel", "الكود والبيانات على GitHub"]],
      foot: "سنابل · مشروع تخرج، كلية الحاسبات والذكاء الاصطناعي، 2026. كل رقم في هذه الصفحة محسوب من ملفات النتائج.",
    },
    en: {
      brand: "Sanabel",
      nav_examples: "Real examples",
      g_h: "Real examples, mistakes included",
      g_p: "<p>These are images the model never saw in training, drawn <b>at random</b> with a fixed seed, with no hand-picking. What the model said is shown as it is, right or wrong. Only images whose licence allows redistribution are used.</p>",
      g_int: "Internal test: images not used in training, from the training sources",
      g_bd: "Bangladesh: a country none of whose images were used in training",
      g_swipe: "Swipe for more →",
      g_all: "Show mistakes only", g_errs: "Show all",
      g_acc: "The model's real accuracy on all images from these sources: {a}% internal ({an} images), {b}% Bangladesh ({bn} images).",
      g_true: "Truth", g_pred: "Model", g_ok: "correct", g_bad: "wrong", g_unsure: "said: not sure",
      g_credit: "Image sources: kushagra3204/wheat-plant-diseases (CC0), freedomfighter1290/wheat-disease (MIT), Mendeley Data 5gc7hwydwg, Bangladesh (CC BY 4.0).",
      names: {yellow_rust: "Yellow rust", leaf_rust: "Leaf rust", stem_rust: "Stem rust", powdery_mildew: "Powdery mildew", septoria: "Septoria", tan_spot: "Tan spot", blast: "Wheat blast", fusarium_head_blight: "Fusarium head blight", healthy: "Healthy"},
      nav_why: "Why", nav_finding: "Finding",
      why_h: "Why wheat, and why Egypt?",
      why_lead: "Subsidised bread reaches more than 60 million Egyptians, and Egypt is one of the world's largest wheat importers. Every tonne lost to disease in the field is a tonne bought abroad in hard currency.",
      why_cards: "<div><b dir=\"ltr\">$3.7B</b><span>value of Egypt's wheat imports in 2025, about 13.2 million tonnes</span></div><div><b dir=\"ltr\">124B EGP</b><span>bread subsidy in the 2025/2026 budget</span></div><div><b dir=\"ltr\">10–40%</b><span>of yield lost by rust-susceptible cultivars in Egypt in epidemic years</span></div><div><b dir=\"ltr\">≈ $28M</b><span>value of each 1% of the local harvest at import prices</span></div>",
      why_p: "<p><b>A real national problem.</b> Rust spreads fast in cool, humid weather, and acting early is what saves the crop.</p><p><b>A solution within reach.</b> Diagnosis by eye needs an expert, and there is not one in every field. A phone is there, and our app works offline.</p><p><b>An open scientific question.</b> Papers report 95–99% accuracy. Does it hold on new photos? A farmer should not rely on a number nobody has tested. That is what we measured.</p>",
      why_note: "The US$28 million figure is an illustration: 1% of a harvest of about 10 million tonnes is 100,000 tonnes, at the average 2025 import price (about US$280 per tonne). It shows what is at stake, not what the app saves. Sources: <a href=\"https://ukragroconsult.com/en/news/egypts-wheat-imports-fell-by-8-in-2025/\" target=\"_blank\" rel=\"noopener\">imports</a>, <a href=\"https://www.worldstopexports.com/wheat-imports-by-country/\" target=\"_blank\" rel=\"noopener\">their value</a>, <a href=\"https://english.ahram.org.eg/News/575108.aspx\" target=\"_blank\" rel=\"noopener\">production</a>, <a href=\"https://edgeconsultancykw.com/egypt-raises-fuel-prices-up-to-19-2-keeps-subsidized-bread-at-20-piasters/\" target=\"_blank\" rel=\"noopener\">bread subsidy</a>, <a href=\"https://journals.ekb.eg/article_234551.html\" target=\"_blank\" rel=\"noopener\">rust losses 1</a>, <a href=\"https://journals.ekb.eg/article_92381.html\" target=\"_blank\" rel=\"noopener\">rust losses 2</a>.", nav_app: "App", nav_outputs: "Contributions", nav_results: "Full results",
      lang: "العربية",
      kicker: "Graduation project · Computer Science & AI · 2026",
      h1: "Trained the usual way, a wheat disease model scores 0.94. On photos from a source it has never seen, it scores 0.73.",
      lead: "We audited 18 public wheat disease datasets and found that most of this gap comes from duplicated images: the same photo sits in both the training and the test set. We built a benchmark without them, measured what actually holds up in four countries, and turned the result into Sanabel, a 16 MB model that diagnoses nine wheat conditions offline on a phone.",
      b_paper: "Paper (PDF)", b_app: "Android app", b_report: "Project report", b_code: "Code on GitHub",
      st: [["66.8%", "of published images are duplicates"], ["86.8%", "of test images have a copy in training under a random split"],
           ["18", "public sources, 82,973 files"], ["29", "training experiments, 2.5 M to 304 M parameters"],
           ["4", "countries held out from training"]],
      s1_h: "Reported accuracy was measuring memory, not diagnosis",
      s1_p: "<p>Most papers and projects collect images from public repositories and split them at random into training and test sets. These repositories re-publish the same photos, so a copy lands in training and the original in test, and the model is rewarded for recognising a picture it has already seen.</p><p>We trained the same model both ways. With a random split it scores <b>0.939</b>, then drops to <b>0.734</b> on a source it has never seen: a 20.5-point gap. With our leakage-controlled split the gap is 4.9 points, and the model is better on the new source.</p>",
      s1_cap: "macro-F1 of the same model (EfficientNetV2-S) under two splits. The unseen source is the same in both.",
      s2_h: "Where the copies are",
      s2_p: "<p>We matched every image against every other across sources using pixel hashes and perceptual hashes (dHash). All figures use the most conservative criterion: identical or re-encoded copies only.</p><ul><li>Seven of nine datasets share more than 94% of their images with other datasets.</li><li>The test split published with the largest source is 77.5% contained in its own training split.</li><li>3,208 images carry contradictory labels across sources.</li></ul>",
      s2_cap: "Share of each source's images that have a copy in another source (first nine sources).",
      s2b_p: "<p>We then extended the audit to 18 sources. Two documented research collections turned out to be inside Kaggle compilations we were already training on: <b>93.5%</b> of WFD2020 (Russia) and <b>all</b> 999 public images of the John Innes Centre set (UK). Anyone who tests on them after training on those compilations is testing on images the model has seen.</p>",
      s2b_cap: "Share of each new source's images already present in earlier sources.",
      s3_h: "What holds up once the leakage is removed",
      s3_p: "<p>On the clean benchmark, internal accuracy saturates at about 20 M parameters: EfficientNetV2-S, DINOv2-B and DINOv2-L are not significantly different.</p><p>Accuracy on the unseen source, however, keeps rising with size (0.853, 0.877, 0.921). So we distilled the large model into a small one, with phone-camera degradations during training. The result is a 4 M-parameter model close to the saturation point, and at low resolution as robust as a model about 75 times its size.</p>",
      s3_cap: "Internal and unseen-source macro-F1, ordered by model size. KD = knowledge distillation from DINOv2-L.",
      s4_h: "More diverse data, and countries the model has never seen",
      s4_p: "<p>Before seeing any result we held out sources from Turkey, Bangladesh, Russia and the UK, and never trained on them. We then retrained the same recipes on larger, more diverse data (6,921 to 12,503 images).</p><ul><li>The expert model improved by 6.7 points in Turkey and 7.6 in Bangladesh (p &lt; 10⁻⁵), with no change on the original tests.</li><li>The small model did not benefit from the data alone. It improved only when its teacher was trained on it: the data reaches the phone through the teacher.</li></ul>",
      s4_cap: "macro-F1 on photos from two countries never used in training, same recipe before and after the data expansion.",
      s5_h: "Yellow rust: the disease that matters most",
      s5_p: "<p>Yellow rust is the most damaging wheat disease in Egypt and Sanabel's strongest class. The Turkish field collection is the only available set with severity levels, so we used it to measure what overall accuracy hides.</p><p>Every model detects moderate and severe infection 97–100% of the time. But early, mild infection, when intervention helps most, is mostly missed. More diverse data raised detection of very mild infection from 26% to 61%. This remains our main open limitation.</p>",
      s5_cap: "Yellow-rust detection by severity level, on Turkish field photos never used in training.",
      s6_h: "Sanabel on the phone",
      s6_p: "<p>An Android app that works offline. The user photographs a leaf; the app checks the photo's quality, then shows the diagnosis in Arabic and English with the scientific name, a calibrated confidence and general advice. When the model is not confident it asks for a clearer photo instead of guessing. The photo never leaves the phone.</p>",
      specs: ["9 conditions: 8 diseases and healthy", "16 MB, 4 million parameters", "Offline, no server", "Calibrated confidence with a 'not sure' threshold", "Photo-quality check before diagnosis", "Scan history stored on the phone only"],
      b_apk: "Download the app (APK)",
      apk_note: "A 49 MB APK for modern (64-bit) Android phones. To install: open the file on the phone and allow installation from this source.",
      cls_h: "What it recognises, and its detection rate for each",
      cls_int: "internal test", cls_ext: "external source",
      s7_h: "What the project contributes",
      s7a_h: "For research",
      s7a_p: "<ul><li>To our knowledge, the first published audit of duplication and leakage in wheat disease data, with a decision and a reason recorded for every image.</li><li>A nine-class benchmark that prevents leakage, with an independent external source.</li><li>A simple protocol that applies to any crop: remove duplicates across sources, split by duplicate cluster, test on an unseen source.</li><li>Reproducible code and results: we re-evaluated 13 models from their weights and the results matched exactly.</li></ul>",
      s7b_h: "For farmers and extension workers",
      s7b_p: "<ul><li>Diagnosis from a photo, offline, in Arabic.</li><li>Numbers measured on countries the model has never seen, not on copies of its training data.</li><li>It says 'not sure' when it is not confident, and it never prescribes pesticides.</li><li>Next step: field testing on photos from Egyptian farms.</li></ul>",
      s8_h: "Limitations",
      s8_p: "<ul><li>The model has not yet been tested on photos from Egyptian fields.</li><li>Early, mild infection is mostly missed.</li><li>Some classes come from a single source and have no external test (septoria, tan spot, Fusarium head blight).</li><li>On healthy leaves from Bangladesh, the model flagged 31% as diseased, sometimes with high confidence. False alarms on photos from a new setting are a real problem.</li><li>The small model is weaker on stem rust in the external source (49%) than the expert (81%).</li><li>Loose smut is excluded: after removing duplicates only 227 unique images remained, all from the same compilations.</li></ul>",
      s9_h: "Files",
      files: [["downloads/Sanabel_Paper.pdf", "Research paper"], ["downloads/Sanabel_Report_AR.pdf", "Project report (Arabic)"],
              ["downloads/Sanabel_Report_EN.pdf", "Project report (English)"], ["downloads/Sanabel_Summary.pdf", "One-page summary"],
              ["downloads/sanabel.apk", "Android app"], ["downloads/Sanabel_Audit_Notebook.ipynb", "Notebook to recompute the audit yourself (Kaggle)"], ["downloads/Sanabel_Summary_AR.png", "Summary image (Arabic)"], ["downloads/Sanabel_Summary_EN.png", "Summary image (English)"], ["downloads/Sanabel_Model.onnx", "The model (ONNX)"], ["downloads/Sanabel_Audit_Ledger.csv.gz", "Per-image audit ledger"], ["downloads/Sanabel_Benchmark_Split.csv", "Benchmark split"], ["downloads/Sanabel_Source_Code.zip", "All source code: cleaning, training, app (ZIP)"], ["results.html", "All results and tables"], ["https://github.com/KSABBAS/sanabel", "Code and data on GitHub"]],
      foot: "Sanabel · graduation project, Faculty of Computers and Artificial Intelligence, 2026. Every number on this page is computed from the result files.",
    },
  };

  // detection rate of the released phone model (E28): internal test, external source where one exists
  const CLASSES = [
    ["yellow_rust", "الصدأ الأصفر", "Yellow rust", 0.96, 0.85, true],
    ["leaf_rust", "صدأ الأوراق", "Leaf rust", 0.92, 0.97],
    ["stem_rust", "صدأ الساق", "Stem rust", 0.90, 0.49],
    ["powdery_mildew", "البياض الدقيقي", "Powdery mildew", 0.94, 0.52],
    ["septoria", "تبقع السبتوريا", "Septoria blotch", 0.89, null],
    ["tan_spot", "التبقع الأسمر", "Tan spot", 0.76, null],
    ["blast", "لفحة القمح (البلاست)", "Wheat blast", 0.83, 0.95],
    ["fusarium_head_blight", "لفحة السنابل الفيوزارية", "Fusarium head blight", 0.86, null],
    ["healthy", "سليم", "Healthy", 0.89, 0.95],
  ];
  const SHOTS = ["01_home_ar", "02_result_ar", "05_about_ar"];

  let lang = new URLSearchParams(location.search).get("lang") || localStorage.getItem("sanabel_lang") ||
    ((navigator.language || "").startsWith("ar") ? "ar" : "en");
  const $ = (s) => document.querySelector(s);
  const t = (k) => T[lang][k];

  function render() {
    document.documentElement.lang = lang;
    document.documentElement.dir = lang === "ar" ? "rtl" : "ltr";
    document.querySelectorAll("[data-k]").forEach((n) => { if (t(n.dataset.k) != null) n.textContent = t(n.dataset.k); });
    document.querySelectorAll("[data-kh]").forEach((n) => { n.innerHTML = t(n.dataset.kh); });
    drawFigs();
    document.querySelectorAll("[data-report]").forEach((n) => { n.href = `downloads/Sanabel_Report_${lang === "ar" ? "AR" : "EN"}.pdf`; });
    $("#lang").textContent = t("lang");
    $("#stats").innerHTML = t("st").map(([v, l]) => `<div class="stat"><b dir="ltr">${v}</b><span>${l}</span></div>`).join("");
    $("#specs").innerHTML = t("specs").map((s) => `<li>${s}</li>`).join("");
    $("#classes").innerHTML = CLASSES.map(([id, ar, en, a, b, focus]) => {
      const bar = (v, cls) => v == null ? `<div class="crow"><span>${t(cls)}</span><i>–</i></div>` :
        `<div class="crow"><span>${t(cls)}</span><div class="track"><div class="fill${v < 0.6 ? " low" : ""}" style="width:${v * 100}%"></div></div><i dir="ltr">${Math.round(v * 100)}%</i></div>`;
      return `<div class="cls${focus ? " focus" : ""}"><h4>${lang === "ar" ? ar : en}</h4>${bar(a, "cls_int")}${bar(b, "cls_ext")}</div>`;
    }).join("");
    $("#phones").innerHTML = SHOTS.map((s, i) => `<div class="phone p${i}"><img src="assets/app/${s}.png" alt="" onerror="this.closest('.phone').remove()"></div>`).join("");
    $("#filelist").innerHTML = t("files").map(([href, label]) => `<a class="file" href="${href}" ${href.startsWith("downloads/") || href.endsWith(".zip") ? "download" : 'target="_blank" rel="noopener"'}><span>${label}</span><small dir="ltr">${href.split("/").pop()}</small></a>`).join("");
    gallery();
    const names = TEAM[lang].map((n) => `<span>${n}</span>`).join("");
    const sup = (lang === "ar" ? "إشراف: " : "Supervisor: ") + SUPERVISOR[lang];
    document.querySelectorAll(".team").forEach((n) => { n.innerHTML = `${names}<b>${sup}</b>`; });
    const authors = TEAM.en.join(" and ");
    $("#cite").textContent = `@misc{sanabel2026,\n  title  = {How Much of Wheat Disease Recognition Is Real? Auditing 18 Public Datasets,\n            and a Distilled Model That Runs Offline},\n  author = {${authors}},\n  year   = {2026},\n  note   = {Graduation project${SUPERVISOR ? ", supervised by " + SUPERVISOR : ""}}\n}`;
  }
  const phone = window.matchMedia("(max-width: 560px)");
  function drawFigs() {
    const key = lang + (phone.matches ? "_m" : "");
    document.querySelectorAll("[data-fig]").forEach((n) => {
      const f = window.SANABEL_FIGS[n.dataset.fig] || {};
      n.innerHTML = f[key] || f[lang] || "";
    });
  }
  phone.addEventListener("change", drawFigs);
  let onlyErrors = false;
  function gallery() {
    const G = window.SANABEL_GALLERY;
    if (!G) { $("#examples").remove(); return; }
    const N = t("names");
    const card = (e) => {
      const ok = e.correct;
      return `<figure class="gcard ${ok ? "ok" : "bad"}"><img src="${e.img}" alt="" loading="lazy">
        <figcaption><div class="grow"><span>${t("g_true")}</span><b>${N[e.label]}</b></div>
        <div class="grow"><span>${t("g_pred")}</span><b>${N[e.pred]}</b><i dir="ltr">${Math.round(e.conf * 100)}%</i></div>
        <div class="gtag">${ok ? t("g_ok") : t("g_bad")}${e.unsure ? " · " + t("g_unsure") : ""}</div></figcaption></figure>`;
    };
    for (const pool of ["internal", "bangladesh"]) {
      const items = G.items.filter((e) => e.pool === pool && (!onlyErrors || !e.correct));
      $("#g-" + pool).innerHTML = items.map(card).join("");
    }
    const A = G.accuracy;
    $("#gacc").textContent = t("g_acc").replace("{a}", (100 * A.internal_open).toFixed(1)).replace("{an}", A.internal_open_n)
      .replace("{b}", (100 * A.bangladesh).toFixed(1)).replace("{bn}", A.bangladesh_n);
    $("#gfilter").textContent = onlyErrors ? t("g_errs") : t("g_all");
  }
  document.addEventListener("click", (ev) => { if (ev.target.id === "gfilter") { onlyErrors = !onlyErrors; gallery(); } });
  $("#lang").addEventListener("click", () => { lang = lang === "ar" ? "en" : "ar"; localStorage.setItem("sanabel_lang", lang); render(); });
  render();
})();
