import 'dart:io';
import 'dart:typed_data';

import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_localizations/flutter_localizations.dart';
import 'package:image_picker/image_picker.dart';

import 'classifier.dart';
import 'history.dart';
import 'strings.dart';

const green = Color(0xFF1F4D2B);
const gold = Color(0xFFC99A2E);
const paper = Color(0xFFF7F4EC);
const ink = Color(0xFF1B1B1B);
const muted = Color(0xFF5F5F5A);
const warn = Color(0xFFB4541A);

final classifier = Classifier();
final langNotifier = ValueNotifier<String>('ar');

void main() {
  WidgetsFlutterBinding.ensureInitialized();
  final sys = WidgetsBinding.instance.platformDispatcher.locale.languageCode;
  langNotifier.value = sys == 'en' ? 'en' : 'ar';
  runApp(const SanabelApp());
}

class SanabelApp extends StatelessWidget {
  const SanabelApp({super.key});
  @override
  Widget build(BuildContext context) {
    return ValueListenableBuilder<String>(
      valueListenable: langNotifier,
      builder: (context, lang, _) {
        S.lang = lang;
        final scheme = ColorScheme.fromSeed(seedColor: green, primary: green, secondary: gold, surface: paper);
        return MaterialApp(
          title: 'Sanabel',
          debugShowCheckedModeBanner: false,
          locale: Locale(lang),
          supportedLocales: const [Locale('ar'), Locale('en')],
          localizationsDelegates: const [
            GlobalMaterialLocalizations.delegate,
            GlobalWidgetsLocalizations.delegate,
            GlobalCupertinoLocalizations.delegate,
          ],
          theme: ThemeData(
            useMaterial3: true,
            colorScheme: scheme,
            scaffoldBackgroundColor: paper,
            fontFamily: 'Cairo',
            appBarTheme: const AppBarTheme(backgroundColor: paper, foregroundColor: ink, elevation: 0, centerTitle: false),
            cardTheme: CardThemeData(
              color: Colors.white,
              elevation: 0,
              margin: EdgeInsets.zero,
              shape: RoundedRectangleBorder(
                  borderRadius: BorderRadius.circular(16), side: const BorderSide(color: Color(0x14000000))),
            ),
          ),
          // keyed by language: every page reads S.t() directly, so a language change must rebuild the tree
          home: Shell(key: ValueKey(lang)),
        );
      },
    );
  }
}

// ------------------------------------------------------------------ shell with bottom navigation
class Shell extends StatefulWidget {
  const Shell({super.key});
  @override
  State<Shell> createState() => _ShellState();
}

class _ShellState extends State<Shell> {
  static int tab = 0;   // kept across the rebuild that a language change causes
  final historyKey = GlobalKey<_HistoryPageState>();
  @override
  Widget build(BuildContext context) {
    final pages = [const HomePage(), HistoryPage(key: historyKey), const AboutPage()];
    return Scaffold(
      body: SafeArea(child: IndexedStack(index: tab, children: pages)),
      bottomNavigationBar: NavigationBar(
        selectedIndex: tab,
        backgroundColor: Colors.white,
        indicatorColor: gold.withValues(alpha: 0.25),
        onDestinationSelected: (i) {
          setState(() => tab = i);
          if (i == 1) historyKey.currentState?.reload();
        },
        destinations: [
          NavigationDestination(key: const Key('tab_scan'), icon: const Icon(Icons.center_focus_strong_outlined), label: S.t('scan')),
          NavigationDestination(key: const Key('tab_history'), icon: const Icon(Icons.history), label: S.t('history')),
          NavigationDestination(key: const Key('tab_about'), icon: const Icon(Icons.info_outline), label: S.t('about')),
        ],
      ),
    );
  }
}

Widget langButton() => TextButton(
      key: const Key('lang'),
      onPressed: () => langNotifier.value = S.ar ? 'en' : 'ar',
      child: Text(S.t('lang'), style: const TextStyle(color: green, fontWeight: FontWeight.w600)),
    );

Widget sectionTitle(String s) => Padding(
      padding: const EdgeInsets.fromLTRB(4, 22, 4, 10),
      child: Text(s, style: const TextStyle(fontSize: 17, fontWeight: FontWeight.w700, color: ink)),
    );

// ------------------------------------------------------------------ home
class HomePage extends StatelessWidget {
  const HomePage({super.key});

  Future<void> _pick(BuildContext context, ImageSource src) async {
    final f = await ImagePicker().pickImage(source: src, maxWidth: 1600, maxHeight: 1600, imageQuality: 95);
    if (f == null || !context.mounted) return;
    final bytes = await f.readAsBytes();
    if (!context.mounted) return;
    Navigator.of(context).push(MaterialPageRoute(builder: (_) => ResultPage(bytes: bytes, save: true)));
  }

  Future<void> _sample(BuildContext context, String id) async {
    final d = await rootBundle.load('assets/samples/$id.jpg');
    if (!context.mounted) return;
    Navigator.of(context)
        .push(MaterialPageRoute(builder: (_) => ResultPage(bytes: d.buffer.asUint8List(), save: false)));
  }

  @override
  Widget build(BuildContext context) {
    return ListView(
      padding: const EdgeInsets.fromLTRB(18, 8, 18, 28),
      children: [
        Row(children: [
          const _Mark(),
          const SizedBox(width: 10),
          Text(S.t('app'), style: const TextStyle(fontSize: 24, fontWeight: FontWeight.w800, color: green)),
          const Spacer(),
          langButton(),
        ]),
        const SizedBox(height: 14),
        Container(
          padding: const EdgeInsets.all(20),
          decoration: BoxDecoration(
            borderRadius: BorderRadius.circular(20),
            gradient: const LinearGradient(
                colors: [Color(0xFF1F4D2B), Color(0xFF2F6B3A)], begin: Alignment.topLeft, end: Alignment.bottomRight),
          ),
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text(S.t('tagline'),
                style: const TextStyle(color: Colors.white, fontSize: 20, height: 1.45, fontWeight: FontWeight.w700)),
            const SizedBox(height: 10),
            Row(children: [
              const Icon(Icons.wifi_off_rounded, color: Color(0xFFE8D7A6), size: 18),
              const SizedBox(width: 6),
              Expanded(
                  child: Text(S.t('offline'), style: const TextStyle(color: Color(0xFFE8D7A6), fontSize: 13.5))),
            ]),
            const SizedBox(height: 18),
            SizedBox(
              width: double.infinity,
              child: FilledButton.icon(
                key: const Key('btn_camera'),
                style: FilledButton.styleFrom(
                    backgroundColor: gold,
                    foregroundColor: ink,
                    padding: const EdgeInsets.symmetric(vertical: 15),
                    shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14))),
                onPressed: () => _pick(context, ImageSource.camera),
                icon: const Icon(Icons.photo_camera_rounded),
                label: Text(S.t('scan'), style: const TextStyle(fontSize: 17, fontWeight: FontWeight.w700)),
              ),
            ),
            const SizedBox(height: 10),
            SizedBox(
              width: double.infinity,
              child: OutlinedButton.icon(
                key: const Key('btn_gallery'),
                style: OutlinedButton.styleFrom(
                    foregroundColor: Colors.white,
                    side: const BorderSide(color: Color(0x80FFFFFF)),
                    padding: const EdgeInsets.symmetric(vertical: 13),
                    shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14))),
                onPressed: () => _pick(context, ImageSource.gallery),
                icon: const Icon(Icons.photo_library_outlined),
                label: Text(S.t('gallery'), style: const TextStyle(fontSize: 15)),
              ),
            ),
          ]),
        ),
        sectionTitle(S.t('samples')),
        SizedBox(
          height: 132,
          child: ListView.separated(
            scrollDirection: Axis.horizontal,
            itemCount: sampleIds.length,
            separatorBuilder: (_, __) => const SizedBox(width: 10),
            itemBuilder: (context, i) {
              final id = sampleIds[i];
              return InkWell(
                key: Key('sample_$id'),
                borderRadius: BorderRadius.circular(14),
                onTap: () => _sample(context, id),
                child: SizedBox(
                  width: 108,
                  child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    ClipRRect(
                      borderRadius: BorderRadius.circular(14),
                      child: Image.asset('assets/samples/$id.jpg', width: 108, height: 92, fit: BoxFit.cover),
                    ),
                    const SizedBox(height: 6),
                    Text(diseases[id]!.name,
                        maxLines: 1, overflow: TextOverflow.ellipsis, style: const TextStyle(fontSize: 12.5, color: muted)),
                  ]),
                ),
              );
            },
          ),
        ),
        sectionTitle(S.t('focus')),
        Card(
          child: Padding(
            padding: const EdgeInsets.all(16),
            child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
              Container(
                width: 6,
                height: 74,
                decoration: BoxDecoration(color: gold, borderRadius: BorderRadius.circular(3)),
              ),
              const SizedBox(width: 12),
              Expanded(
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Text(diseases['yellow_rust']!.name, style: const TextStyle(fontSize: 16, fontWeight: FontWeight.w700)),
                  const SizedBox(height: 4),
                  Text(S.t('focus_body'), style: const TextStyle(fontSize: 13.5, height: 1.6, color: muted)),
                ]),
              ),
            ]),
          ),
        ),
        sectionTitle(S.t('tips_h')),
        for (final k in ['tip1', 'tip2', 'tip3'])
          Padding(
            padding: const EdgeInsets.only(bottom: 8),
            child: Row(children: [
              const Icon(Icons.check_circle_outline, size: 18, color: green),
              const SizedBox(width: 8),
              Expanded(child: Text(S.t(k), style: const TextStyle(fontSize: 14, color: ink))),
            ]),
          ),
      ],
    );
  }
}

/// Small wheat-ear mark drawn in code (no image asset needed).
class _Mark extends StatelessWidget {
  const _Mark();
  @override
  Widget build(BuildContext context) => SizedBox(width: 30, height: 30, child: CustomPaint(painter: _MarkPainter()));
}

class _MarkPainter extends CustomPainter {
  @override
  void paint(Canvas c, Size s) {
    final p = Paint()..color = gold;
    final stem = Paint()
      ..color = green
      ..strokeWidth = 2.2
      ..strokeCap = StrokeCap.round;
    c.drawLine(Offset(s.width / 2, s.height * 0.98), Offset(s.width / 2, s.height * 0.12), stem);
    for (var i = 0; i < 4; i++) {
      final y = s.height * (0.22 + i * 0.17);
      for (final dir in [-1.0, 1.0]) {
        c.save();
        c.translate(s.width / 2 + dir * s.width * 0.14, y);
        c.rotate(dir * 0.55);
        c.drawOval(Rect.fromCenter(center: Offset.zero, width: s.width * 0.22, height: s.height * 0.16), p);
        c.restore();
      }
    }
    c.drawOval(Rect.fromCenter(center: Offset(s.width / 2, s.height * 0.1), width: s.width * 0.16, height: s.height * 0.18), p);
  }

  @override
  bool shouldRepaint(covariant CustomPainter oldDelegate) => false;
}

// ------------------------------------------------------------------ result
class ResultPage extends StatefulWidget {
  final Uint8List bytes;
  final bool save;
  const ResultPage({super.key, required this.bytes, required this.save});
  @override
  State<ResultPage> createState() => _ResultPageState();
}

class _ResultPageState extends State<ResultPage> {
  Prediction? pred;
  Object? error;
  bool loading = true;

  @override
  void initState() {
    super.initState();
    _run();
  }

  Future<void> _run() async {
    try {
      final p = await classifier.classify(widget.bytes);
      if (widget.save) await History.add(widget.bytes, p.top, p.confidence, p.ranked);
      if (mounted) setState(() => pred = p);
    } catch (e) {
      if (mounted) setState(() => error = e);
    } finally {
      if (mounted) setState(() => loading = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    return Scaffold(
      appBar: AppBar(title: Text(S.t('result'), style: const TextStyle(fontWeight: FontWeight.w700))),
      body: ListView(
        padding: const EdgeInsets.fromLTRB(18, 4, 18, 28),
        children: [
          ClipRRect(
            borderRadius: BorderRadius.circular(18),
            child: AspectRatio(aspectRatio: 4 / 3, child: Image.memory(widget.bytes, fit: BoxFit.cover)),
          ),
          const SizedBox(height: 16),
          if (loading)
            Padding(
              padding: const EdgeInsets.all(24),
              child: Column(children: [
                const CircularProgressIndicator(color: green),
                const SizedBox(height: 12),
                Text(classifier.ready ? S.t('analysing') : S.t('loading'), style: const TextStyle(color: muted)),
              ]),
            ),
          if (error != null) Text('$error', style: const TextStyle(color: warn)),
          if (pred != null) ..._result(pred!),
        ],
      ),
    );
  }

  List<Widget> _result(Prediction p) {
    final d = diseases[p.top]!;
    final unsure = Classifier.unsure(p);
    final rustPair = !unsure && Classifier.rustPair(p);
    final pct = (double v) => '${(v * 100).toStringAsFixed(1)}%';
    return [
      if (unsure || rustPair)
        Container(
          key: const Key('unsure'),
          margin: const EdgeInsets.only(bottom: 14),
          padding: const EdgeInsets.all(14),
          decoration: BoxDecoration(
              color: const Color(0xFFFFF3E6),
              borderRadius: BorderRadius.circular(14),
              border: Border.all(color: const Color(0xFFF0C9A3))),
          child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
            const Icon(Icons.error_outline, color: warn),
            const SizedBox(width: 10),
            Expanded(
                child: Text(S.t(unsure ? 'unsure' : 'unsure_rust'),
                    style: const TextStyle(fontSize: 14, height: 1.55, color: ink))),
          ]),
        ),
      Card(
        child: Padding(
          padding: const EdgeInsets.all(18),
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Row(children: [
              Expanded(
                child: Text(d.name,
                    key: const Key('result_name'),
                    style: TextStyle(
                        fontSize: 22, fontWeight: FontWeight.w800, color: p.top == 'healthy' ? green : ink)),
              ),
              if (d.serious)
                Container(
                  padding: const EdgeInsets.symmetric(horizontal: 10, vertical: 3),
                  decoration: BoxDecoration(color: const Color(0xFFFBE9E0), borderRadius: BorderRadius.circular(20)),
                  child: Text(S.ar ? 'خطير' : 'serious',
                      style: const TextStyle(color: warn, fontSize: 12, fontWeight: FontWeight.w700)),
                ),
            ]),
            if (d.sci.isNotEmpty)
              Directionality(
                textDirection: TextDirection.ltr,
                child: Text(d.sci, style: const TextStyle(fontStyle: FontStyle.italic, color: muted, fontSize: 13.5)),
              ),
            const SizedBox(height: 14),
            Row(children: [
              Text(S.t('confidence'), style: const TextStyle(color: muted)),
              const Spacer(),
              Directionality(
                  textDirection: TextDirection.ltr,
                  child: Text(pct(p.confidence), style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 16))),
            ]),
            const SizedBox(height: 6),
            _Bar(value: p.confidence, color: unsure ? warn : green, height: 10),
            const SizedBox(height: 16),
            Text(S.t('others'), style: const TextStyle(color: muted, fontSize: 13)),
            const SizedBox(height: 6),
            for (final r in p.ranked.skip(1).take(2))
              Padding(
                padding: const EdgeInsets.only(bottom: 8),
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Row(children: [
                    Expanded(child: Text(diseases[r.key]!.name, style: const TextStyle(fontSize: 13.5))),
                    Directionality(
                        textDirection: TextDirection.ltr, child: Text(pct(r.value), style: const TextStyle(fontSize: 13.5))),
                  ]),
                  const SizedBox(height: 4),
                  _Bar(value: r.value, color: const Color(0xFF9AA59C), height: 6),
                ]),
              ),
          ]),
        ),
      ),
      const SizedBox(height: 12),
      Card(
        child: Padding(
          padding: const EdgeInsets.all(18),
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text(S.t('advice'), style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 15)),
            const SizedBox(height: 6),
            Text(d.advice, style: const TextStyle(height: 1.65, fontSize: 14)),
            const SizedBox(height: 10),
            Text(S.t('agronomist'), style: const TextStyle(color: muted, fontSize: 12.5, height: 1.5)),
          ]),
        ),
      ),
      const SizedBox(height: 12),
      Card(
        child: Padding(
          padding: const EdgeInsets.all(18),
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text(S.t('q_h'), style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 15)),
            const SizedBox(height: 8),
            Wrap(spacing: 8, runSpacing: 8, children: [
              _chip(S.t('q_light'), p.quality.light),
              _chip(S.t('q_sharp'), p.quality.sharp),
              _chip(S.t('q_size'), p.quality.size),
            ]),
            if (!p.quality.ok) ...[
              const SizedBox(height: 8),
              Text(S.t('q_note'), style: const TextStyle(color: warn, fontSize: 13)),
            ],
            const SizedBox(height: 10),
            Text('${S.t('ms')}: ${p.ms.toStringAsFixed(0)} ms', style: const TextStyle(color: muted, fontSize: 12.5)),
          ]),
        ),
      ),
      const SizedBox(height: 18),
      FilledButton.icon(
        style: FilledButton.styleFrom(
            backgroundColor: green,
            padding: const EdgeInsets.symmetric(vertical: 14),
            shape: RoundedRectangleBorder(borderRadius: BorderRadius.circular(14))),
        onPressed: () => Navigator.of(context).pop(),
        icon: const Icon(Icons.photo_camera_outlined),
        label: Text(S.t('again'), style: const TextStyle(fontSize: 16)),
      ),
    ];
  }

  Widget _chip(String label, String v) {
    final good = v == 'good';
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 12, vertical: 6),
      decoration: BoxDecoration(
          color: good ? const Color(0xFFE8F1E8) : const Color(0xFFFBE9E0), borderRadius: BorderRadius.circular(20)),
      child: Text('$label: ${S.t('q_$v')}',
          style: TextStyle(fontSize: 12.5, color: good ? green : warn, fontWeight: FontWeight.w600)),
    );
  }
}

class _Bar extends StatelessWidget {
  final double value, height;
  final Color color;
  const _Bar({required this.value, required this.color, required this.height});
  @override
  Widget build(BuildContext context) => ClipRRect(
        borderRadius: BorderRadius.circular(height),
        child: LinearProgressIndicator(
            value: value.clamp(0.0, 1.0), minHeight: height, color: color, backgroundColor: const Color(0xFFEAE6DC)),
      );
}

// ------------------------------------------------------------------ history
class HistoryPage extends StatefulWidget {
  const HistoryPage({super.key});
  @override
  State<HistoryPage> createState() => _HistoryPageState();
}

class _HistoryPageState extends State<HistoryPage> {
  List<Scan> scans = [];
  @override
  void initState() {
    super.initState();
    reload();
  }

  Future<void> reload() async {
    final s = await History.load();
    if (mounted) setState(() => scans = s);
  }

  @override
  Widget build(BuildContext context) {
    return ListView(
      padding: const EdgeInsets.fromLTRB(18, 8, 18, 28),
      children: [
        Row(children: [
          Text(S.t('history'), style: const TextStyle(fontSize: 22, fontWeight: FontWeight.w800)),
          const Spacer(),
          if (scans.isNotEmpty)
            IconButton(
              icon: const Icon(Icons.delete_outline),
              tooltip: S.t('clear'),
              onPressed: () async {
                final ok = await showDialog<bool>(
                  context: context,
                  builder: (c) => AlertDialog(
                    content: Text(S.t('clear_q')),
                    actions: [
                      TextButton(onPressed: () => Navigator.pop(c, false), child: Text(S.t('no'))),
                      TextButton(onPressed: () => Navigator.pop(c, true), child: Text(S.t('yes'))),
                    ],
                  ),
                );
                if (ok == true) {
                  await History.clear();
                  reload();
                }
              },
            ),
        ]),
        const SizedBox(height: 10),
        if (scans.isEmpty)
          Padding(
            padding: const EdgeInsets.only(top: 40),
            child: Text(S.t('no_history'), textAlign: TextAlign.center, style: const TextStyle(color: muted)),
          ),
        for (final s in scans)
          Padding(
            padding: const EdgeInsets.only(bottom: 10),
            child: Card(
              child: ListTile(
                contentPadding: const EdgeInsets.symmetric(horizontal: 12, vertical: 6),
                leading: ClipRRect(
                  borderRadius: BorderRadius.circular(10),
                  child: File(s.thumb).existsSync()
                      ? Image.file(File(s.thumb), width: 56, height: 56, fit: BoxFit.cover)
                      : const SizedBox(width: 56, height: 56),
                ),
                title: Text(diseases[s.top]?.name ?? s.top, style: const TextStyle(fontWeight: FontWeight.w700)),
                subtitle: Text(
                    '${(s.confidence * 100).toStringAsFixed(0)}% · ${s.at.year}-${_two(s.at.month)}-${_two(s.at.day)} ${_two(s.at.hour)}:${_two(s.at.minute)}',
                    textDirection: TextDirection.ltr,
                    textAlign: S.ar ? TextAlign.right : TextAlign.left),
              ),
            ),
          ),
      ],
    );
  }

  String _two(int v) => v.toString().padLeft(2, '0');
}

// ------------------------------------------------------------------ about
class AboutPage extends StatelessWidget {
  const AboutPage({super.key});
  @override
  Widget build(BuildContext context) {
    return ListView(
      padding: const EdgeInsets.fromLTRB(18, 8, 18, 28),
      children: [
        Row(children: [
          Text(S.t('about'), style: const TextStyle(fontSize: 22, fontWeight: FontWeight.w800)),
          const Spacer(),
          langButton(),
        ]),
        sectionTitle(S.t('research')),
        Text(S.t('research_body'), style: const TextStyle(height: 1.7, fontSize: 14)),
        sectionTitle(S.t('model_h')),
        Text(S.t('model_body'), style: const TextStyle(height: 1.7, fontSize: 14)),
        const SizedBox(height: 12),
        Row(children: [
          Expanded(child: _Stat(value: '0.876', label: S.t('m_test'))),
          const SizedBox(width: 10),
          Expanded(child: _Stat(value: '0.836', label: S.t('m_ext'))),
        ]),
        sectionTitle(S.t('library')),
        for (final d in diseases.values)
          Padding(
            padding: const EdgeInsets.only(bottom: 10),
            child: Card(
              child: Padding(
                padding: const EdgeInsets.all(14),
                child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                  Row(children: [
                    Expanded(child: Text(d.name, style: const TextStyle(fontWeight: FontWeight.w700, fontSize: 15))),
                    Text(S.t(d.organ == 'head' ? 'organ_head' : 'organ_leaf'),
                        style: const TextStyle(color: muted, fontSize: 12)),
                  ]),
                  if (d.sci.isNotEmpty)
                    Directionality(
                        textDirection: TextDirection.ltr,
                        child: Text(d.sci, style: const TextStyle(fontStyle: FontStyle.italic, color: muted, fontSize: 12.5))),
                  const SizedBox(height: 8),
                  Text(d.advice, style: const TextStyle(fontSize: 13, height: 1.55)),
                  const SizedBox(height: 10),
                  Row(children: [
                    Text('${S.t('recall_int')} ', style: const TextStyle(fontSize: 12, color: muted)),
                    Text('${((d.recallInt ?? 0) * 100).round()}%',
                        style: const TextStyle(fontSize: 12.5, fontWeight: FontWeight.w700)),
                    const SizedBox(width: 14),
                    if (d.recallExt != null) ...[
                      Text('${S.t('recall_ext')} ', style: const TextStyle(fontSize: 12, color: muted)),
                      Text('${(d.recallExt! * 100).round()}%',
                          style: TextStyle(
                              fontSize: 12.5,
                              fontWeight: FontWeight.w700,
                              color: d.recallExt! < 0.6 ? warn : ink)),
                    ],
                  ]),
                ]),
              ),
            ),
          ),
        sectionTitle(S.t('lim_h')),
        for (final k in ['lim1', 'lim2', 'lim3', 'lim4'])
          Padding(
            padding: const EdgeInsets.only(bottom: 10),
            child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
              const Padding(padding: EdgeInsets.only(top: 8), child: Icon(Icons.circle, size: 6, color: gold)),
              const SizedBox(width: 10),
              Expanded(child: Text(S.t(k), style: const TextStyle(height: 1.6, fontSize: 13.5))),
            ]),
          ),
        const SizedBox(height: 10),
        Text(S.t('agronomist'), style: const TextStyle(color: muted, fontSize: 12.5)),
      ],
    );
  }
}

class _Stat extends StatelessWidget {
  final String value, label;
  const _Stat({required this.value, required this.label});
  @override
  Widget build(BuildContext context) => Card(
        child: Padding(
          padding: const EdgeInsets.all(14),
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Text(value, style: const TextStyle(fontSize: 24, fontWeight: FontWeight.w800, color: green)),
            const SizedBox(height: 2),
            Text(label, style: const TextStyle(fontSize: 12, color: muted, height: 1.4)),
          ]),
        ),
      );
}
