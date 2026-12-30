import 'dart:async';
import 'dart:convert';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:http/http.dart' as http;

/// Comma-separated list of API base URLs (primary first), e.g. https://api.example.com,https://api2.example.net
const _apiBases = String.fromEnvironment('API_BASES');
const _defaultBase = String.fromEnvironment('API_BASE', defaultValue: 'https://api.example.com');
/// Development only: permit http:// and ws:// endpoints.
const _allowCleartext = bool.fromEnvironment('ALLOW_CLEARTEXT');

/// Ordered list of API / signaling endpoints with failover. Built-in endpoints (compile time) are never
/// removed; the server may add more via GET /network/config, but only secure (https/wss) ones are accepted.
class Endpoints {
  static const _s = FlutterSecureStorage();
  static List<String> _api = _builtIn();
  static List<String> _ws = [];
  static int _ai = 0, _wi = 0;

  static List<String> _builtIn() {
    final l = clean((_apiBases.isEmpty ? _defaultBase : _apiBases).split(','));
    return l.isEmpty ? [_defaultBase] : l;
  }

  static bool _secure(String u, bool ws) => _allowCleartext || u.startsWith(ws ? 'wss://' : 'https://');

  static List<String> clean(Iterable<String> v, {bool ws = false}) => v
      .map((e) => e.trim().replaceAll(RegExp(r'/+$'), ''))
      .where((e) => e.isNotEmpty && _secure(e, ws)).toSet().toList();

  static List<String> get api => List.unmodifiable(_api);
  static List<String> get signaling => List.unmodifiable(_ws);
  static int get count => _api.length;
  static String get base => _api[_ai % _api.length];
  static void failApi() { _ai = (_ai + 1) % _api.length; }
  static void failWs() { if (_ws.isNotEmpty) { _wi = (_wi + 1) % _ws.length; } else { failApi(); } }

  /// WebSocket URL for the signaling endpoint currently preferred.
  static String wsUrl(String credential, {bool ticket = false}) {
    final u = _ws.isNotEmpty ? _ws[_wi % _ws.length] : '${base.replaceFirst(RegExp(r'^http'), 'ws')}/ws';
    return '$u?${ticket ? 'ticket' : 'token'}=$credential';
  }

  /// Every signaling URL worth testing: explicit server-provided ones, otherwise one derived from each API base.
  static List<String> wsUrls(String credential, {bool ticket = false}) {
    final k = ticket ? 'ticket' : 'token';
    return _ws.isNotEmpty ? _ws.map((u) => '$u?$k=$credential').toList() : _api.map((b) => '${b.replaceFirst(RegExp(r'^http'), 'ws')}/ws?$k=$credential').toList();
  }

  static Future<void> load() async {
    try {
      final raw = await _s.read(key: 'endpoints');
      if (raw != null) _merge(jsonDecode(raw));
    } catch (_) {}
  }

  static void _merge(Map m) {
    _api = clean([..._builtIn(), ...List<String>.from(m['api'] ?? const [])]);
    _ws = clean(List<String>.from(m['ws'] ?? const []), ws: true);
    _ai %= _api.length;
    _wi = _ws.isEmpty ? 0 : _wi % _ws.length;
  }

  /// Applies GET /network/config. Insecure URLs are silently dropped.
  static Future<void> update(Map cfg) async {
    final m = {'api': cfg['api_endpoints'] ?? const [], 'ws': cfg['signaling_endpoints'] ?? const []};
    _merge(m);
    try { await _s.write(key: 'endpoints', value: jsonEncode({'api': _api, 'ws': _ws})); } catch (_) {}
  }

  /// Latency (ms) of GET /healthz per API endpoint, null if unreachable.
  static Future<Map<String, int?>> probeAll() async {
    final out = <String, int?>{};
    await Future.wait(_api.map((b) async {
      final sw = Stopwatch()..start();
      try { final r = await http.get(Uri.parse('$b/healthz')).timeout(const Duration(seconds: 6)); out[b] = r.statusCode == 200 ? sw.elapsedMilliseconds : null; }
      catch (_) { out[b] = null; }
    }));
    return out;
  }
}
