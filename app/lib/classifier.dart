// On-device inference for Sanabel-Lite (EfficientNet-B0 student, ONNX).
// Preprocessing matches evaluation: squash-resize to 224x224, ImageNet mean/std, CHW float32.
import 'dart:convert';
import 'dart:math' as math;
import 'dart:typed_data';

import 'package:flutter/foundation.dart';
import 'package:flutter/services.dart';
import 'package:image/image.dart' as img;
import 'package:onnxruntime/onnxruntime.dart';

class ModelMeta {
  final List<String> classes;
  final int size;
  final List<double> mean, std;
  final String input, output, exp;
  final double temperature, testF1, extF1;
  ModelMeta.fromJson(Map<String, dynamic> j)
      : classes = List<String>.from(j['classes']),
        size = j['img'],
        mean = List<double>.from((j['mean'] as List).map((e) => (e as num).toDouble())),
        std = List<double>.from((j['std'] as List).map((e) => (e as num).toDouble())),
        input = j['input'],
        output = j['output'],
        exp = j['exp'] ?? 'Sanabel-Lite',
        temperature = ((j['temperature'] ?? 1.0) as num).toDouble(),
        testF1 = ((j['test_macro_f1'] ?? 0) as num).toDouble(),
        extF1 = ((j['ext_macro_f1'] ?? 0) as num).toDouble();
}

class Quality {
  final double mean, laplacian;
  final int shortSide;
  Quality(this.mean, this.laplacian, this.shortSide);
  String get light => mean < 50 ? 'dark' : (mean > 215 ? 'bright' : 'good');
  String get sharp => laplacian < 40 ? 'blur' : 'good';
  String get size => shortSide < 200 ? 'small' : 'good';
  bool get ok => light == 'good' && sharp == 'good' && size == 'good';
  Map<String, dynamic> toJson() => {'mean': mean, 'lap': laplacian, 'short': shortSide};
  static Quality fromJson(Map<String, dynamic> j) =>
      Quality((j['mean'] as num).toDouble(), (j['lap'] as num).toDouble(), j['short'] as int);
}

class Prediction {
  final List<MapEntry<String, double>> ranked; // class -> calibrated probability, descending
  final Quality quality;
  final double ms;
  final List<double> logits;
  Prediction(this.ranked, this.quality, this.ms, this.logits);
  String get top => ranked.first.key;
  double get confidence => ranked.first.value;
}

/// Pixels prepared off the UI thread.
class Prepared {
  final Float32List tensor;
  final Quality quality;
  Prepared(this.tensor, this.quality);
}

class _PrepArgs {
  final Uint8List bytes;
  final int size;
  final List<double> mean, std;
  _PrepArgs(this.bytes, this.size, this.mean, this.std);
}

Prepared _prepare(_PrepArgs a) {
  final decoded = img.decodeImage(a.bytes);
  if (decoded == null) throw const FormatException('unreadable image');
  final src = img.bakeOrientation(decoded);
  return prepareImage(src, a.size, a.mean, a.std);
}

/// Public for tests: resize + normalise + quality on an already decoded image.
Prepared prepareImage(img.Image src, int s, List<double> mean, List<double> std) {
  final down = src.width > s || src.height > s;
  final r = img.copyResize(src, width: s, height: s,
      interpolation: down ? img.Interpolation.average : img.Interpolation.linear);
  final n = s * s;
  final x = Float32List(3 * n);
  var i = 0;
  for (var y = 0; y < s; y++) {
    for (var xx = 0; xx < s; xx++) {
      final p = r.getPixel(xx, y);
      x[i] = (p.r / 255.0 - mean[0]) / std[0];
      x[n + i] = (p.g / 255.0 - mean[1]) / std[1];
      x[2 * n + i] = (p.b / 255.0 - mean[2]) / std[2];
      i++;
    }
  }
  return Prepared(x, quality(src));
}

/// Same measures as the web demo: grey 256x256 copy, mean brightness, variance of the Laplacian.
Quality quality(img.Image src) {
  const s = 256;
  final g = img.copyResize(src, width: s, height: s, interpolation: img.Interpolation.average);
  final grey = Float64List(s * s);
  var sum = 0.0;
  for (var y = 0; y < s; y++) {
    for (var x = 0; x < s; x++) {
      final p = g.getPixel(x, y);
      final v = 0.299 * p.r + 0.587 * p.g + 0.114 * p.b;
      grey[y * s + x] = v;
      sum += v;
    }
  }
  var ls = 0.0, lq = 0.0, n = 0;
  for (var y = 1; y < s - 1; y++) {
    for (var x = 1; x < s - 1; x++) {
      final i = y * s + x;
      final l = 4 * grey[i] - grey[i - 1] - grey[i + 1] - grey[i - s] - grey[i + s];
      ls += l;
      lq += l * l;
      n++;
    }
  }
  final lap = lq / n - math.pow(ls / n, 2);
  return Quality(sum / (s * s), lap.toDouble(), math.min(src.width, src.height));
}

class Classifier {
  static const confThreshold = 0.60; // below: "not sure, retake"
  static const rustMargin = 0.20; // two rusts closer than this: rust warning
  static const rusts = {'yellow_rust', 'leaf_rust', 'stem_rust'};

  late final ModelMeta meta;
  OrtSession? _session;
  bool get ready => _session != null;

  Future<void> load() async {
    if (_session != null) return;
    meta = ModelMeta.fromJson(jsonDecode(await rootBundle.loadString('assets/model/onnx_meta.json')));
    OrtEnv.instance.init();
    final raw = await rootBundle.load('assets/model/model.onnx');
    final opts = OrtSessionOptions()..setIntraOpNumThreads(2);
    _session = OrtSession.fromBuffer(raw.buffer.asUint8List(), opts);
  }

  Future<Prepared> prepare(Uint8List bytes) =>
      compute(_prepare, _PrepArgs(bytes, meta.size, meta.mean, meta.std));

  Future<Prediction> classify(Uint8List bytes) async {
    await load();
    final p = await prepare(bytes);
    return run(p);
  }

  Future<Prediction> run(Prepared p) async {
    final s = meta.size;
    final input = OrtValueTensor.createTensorWithDataList(p.tensor, [1, 3, s, s]);
    final ro = OrtRunOptions();
    final sw = Stopwatch()..start();
    final out = await _session!.runAsync(ro, {meta.input: input});
    sw.stop();
    final raw = (out![0]!.value as List).first as List;
    final logits = raw.map((e) => (e as num).toDouble()).toList();
    input.release();
    ro.release();
    for (final o in out) {
      o?.release();
    }
    return Prediction(rank(logits), p.quality, sw.elapsedMicroseconds / 1000.0, logits);
  }

  List<MapEntry<String, double>> rank(List<double> logits) {
    final z = logits.map((v) => v / meta.temperature).toList();
    final mx = z.reduce(math.max);
    final e = z.map((v) => math.exp(v - mx)).toList();
    final se = e.reduce((a, b) => a + b);
    final r = [for (var i = 0; i < e.length; i++) MapEntry(meta.classes[i], e[i] / se)];
    r.sort((a, b) => b.value.compareTo(a.value));
    return r;
  }

  static bool unsure(Prediction p) => p.confidence < confThreshold;
  static bool rustPair(Prediction p) =>
      p.ranked.length > 1 &&
      rusts.contains(p.ranked[0].key) &&
      rusts.contains(p.ranked[1].key) &&
      p.ranked[0].value - p.ranked[1].value < rustMargin;
}
