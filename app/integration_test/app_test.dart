// Runs on an Android emulator in CI:
// 1. golden check: on-device probabilities vs Python onnxruntime on the same files;
// 2. screenshots of the main screens (saved by test_driver/integration_test.dart).
import 'dart:convert';
import 'dart:math' as math;

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_test/flutter_test.dart';
import 'package:integration_test/integration_test.dart';
import 'package:sanabel/classifier.dart';
import 'package:sanabel/main.dart' as app;

Future<void> waitFor(WidgetTester t, Finder f, {int seconds = 120}) async {
  final end = DateTime.now().add(Duration(seconds: seconds));
  while (DateTime.now().isBefore(end)) {
    await t.pump(const Duration(milliseconds: 300));
    if (f.evaluate().isNotEmpty) return;
  }
  throw TestFailure('timeout waiting for $f');
}

void main() {
  final binding = IntegrationTestWidgetsFlutterBinding.ensureInitialized();
  final report = <String, dynamic>{};

  testWidgets('golden: device output matches Python onnxruntime', (tester) async {
    final c = Classifier();
    await c.load();
    final g = jsonDecode(await rootBundle.loadString('assets/golden/expected.json')) as Map<String, dynamic>;
    final items = (g['items'] as List?) ?? const [];
    expect(items, isNotEmpty, reason: 'expected.json was not generated');
    var agree = 0, confidentAgree = 0, confident = 0;
    var maxDiff = 0.0, sumDiff = 0.0;
    final rows = [];
    for (final it in items) {
      final bytes = (await rootBundle.load(it['asset'] as String)).buffer.asUint8List();
      final p = await c.classify(bytes);
      final probs = {for (final e in p.ranked) e.key: e.value};
      final exp = Map<String, dynamic>.from(it['probs'] as Map);
      var d = 0.0;
      for (final k in exp.keys) {
        d = math.max(d, (probs[k]! - (exp[k] as num).toDouble()).abs());
      }
      final same = p.top == it['top'];
      if (same) agree++;
      if ((it['conf'] as num) >= 0.6) {
        confident++;
        if (same) confidentAgree++;
      }
      maxDiff = math.max(maxDiff, d);
      sumDiff += d;
      rows.add({'asset': it['asset'], 'py_top': it['top'], 'py_conf': it['conf'], 'dev_top': p.top,
        'dev_conf': p.confidence, 'max_abs_prob_diff': d, 'ms': p.ms});
    }
    report['golden'] = {'n': items.length, 'top1_agreement': agree / items.length,
      'confident_n': confident, 'confident_agreement': confident == 0 ? 1.0 : confidentAgree / confident,
      'max_abs_prob_diff': maxDiff, 'mean_max_abs_prob_diff': sumDiff / items.length, 'rows': rows};
    binding.reportData = report;
    expect(confident == 0 ? 1.0 : confidentAgree / confident, greaterThanOrEqualTo(0.9));
  });

  testWidgets('screens', (tester) async {
    app.main();
    app.langNotifier.value = 'ar';
    await tester.pump(const Duration(seconds: 1));
    expect(find.text('About the model'), findsNothing, reason: 'Arabic mode must not show English labels');
    await binding.convertFlutterSurfaceToImage();
    await tester.pump(const Duration(seconds: 1));
    await binding.takeScreenshot('01_home_ar');

    await tester.tap(find.byKey(const Key('sample_yellow_rust')));
    await waitFor(tester, find.byKey(const Key('result_name')));
    await tester.pump(const Duration(milliseconds: 600));
    await binding.takeScreenshot('02_result_ar');
    await tester.drag(find.byType(ListView).last, const Offset(0, -700));
    await tester.pump(const Duration(milliseconds: 600));
    await binding.takeScreenshot('03_result_ar_bottom');
    await tester.tap(find.byType(BackButton));   // pageBack() looks for the English tooltip
    await tester.pump(const Duration(seconds: 1));

    await tester.tap(find.byKey(const Key('sample_septoria')));
    await waitFor(tester, find.byKey(const Key('result_name')));
    await tester.pump(const Duration(milliseconds: 600));
    await binding.takeScreenshot('04_result_septoria_ar');
    await tester.tap(find.byType(BackButton));   // pageBack() looks for the English tooltip
    await tester.pump(const Duration(seconds: 1));

    await tester.tap(find.byKey(const Key('tab_about')));
    await tester.pump(const Duration(seconds: 1));
    await binding.takeScreenshot('05_about_ar');

    // switch the way a user does: the language button on the About page
    await tester.tap(find.byKey(const Key('lang')).hitTestable().first);
    await tester.pump(const Duration(seconds: 1));
    expect(find.text('About the model'), findsWidgets, reason: 'the language button must change the text, not only the direction');
    await binding.takeScreenshot('06_about_en');
    await tester.tap(find.byKey(const Key('tab_scan')));
    await tester.pump(const Duration(seconds: 1));
    await binding.takeScreenshot('07_home_en');
    await tester.tap(find.byKey(const Key('sample_healthy')));
    await waitFor(tester, find.byKey(const Key('result_name')));
    await tester.pump(const Duration(milliseconds: 600));
    await binding.takeScreenshot('08_result_en');
  });
}
