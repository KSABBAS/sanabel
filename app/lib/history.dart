// Local scan history: a JSON file plus a small JPEG thumbnail per scan, in the app's documents folder.
import 'dart:convert';
import 'dart:io';
import 'dart:typed_data';

import 'package:image/image.dart' as img;
import 'package:path_provider/path_provider.dart';

class Scan {
  final String id, top;
  final double confidence;
  final DateTime at;
  final String thumb; // file path
  final List<List<dynamic>> ranked; // [[class, p], ...] top 3
  Scan(this.id, this.top, this.confidence, this.at, this.thumb, this.ranked);
  Map<String, dynamic> toJson() =>
      {'id': id, 'top': top, 'conf': confidence, 'at': at.toIso8601String(), 'thumb': thumb, 'ranked': ranked};
  static Scan fromJson(Map<String, dynamic> j) => Scan(j['id'], j['top'], (j['conf'] as num).toDouble(),
      DateTime.parse(j['at']), j['thumb'], List<List<dynamic>>.from(j['ranked'] ?? const []));
}

class History {
  static Future<Directory> _dir() async {
    final d = Directory('${(await getApplicationDocumentsDirectory()).path}/scans');
    if (!d.existsSync()) d.createSync(recursive: true);
    return d;
  }

  static Future<File> _index() async => File('${(await _dir()).path}/index.json');

  static Future<List<Scan>> load() async {
    final f = await _index();
    if (!f.existsSync()) return [];
    try {
      final l = jsonDecode(await f.readAsString()) as List;
      return l.map((e) => Scan.fromJson(e)).toList();
    } catch (_) {
      return [];
    }
  }

  static Future<void> add(Uint8List bytes, String top, double conf, List<MapEntry<String, double>> ranked) async {
    final d = await _dir();
    final id = DateTime.now().millisecondsSinceEpoch.toString();
    final src = img.decodeImage(bytes);
    final path = '${d.path}/$id.jpg';
    if (src != null) {
      final th = img.copyResize(img.bakeOrientation(src), width: 320);
      await File(path).writeAsBytes(img.encodeJpg(th, quality: 80));
    }
    final all = await load();
    all.insert(0, Scan(id, top, conf, DateTime.now(), path, [for (final r in ranked.take(3)) [r.key, r.value]]));
    await (await _index()).writeAsString(jsonEncode(all.map((s) => s.toJson()).toList()));
  }

  static Future<void> clear() async {
    final d = await _dir();
    if (d.existsSync()) d.deleteSync(recursive: true);
  }
}
