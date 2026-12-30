import 'dart:async';
import 'dart:convert';
import 'dart:io';

/// One stage of reaching a service. Stages run in order and stop at the first failure so a result says WHERE it broke.
class Stage {
  final String name; final bool ok; final int ms; final String detail;
  const Stage(this.name, this.ok, this.ms, [this.detail = '']);
}

class ReachResult {
  final String target; final List<Stage> stages; final bool proofOfService;
  const ReachResult(this.target, this.stages, {this.proofOfService = true});
  bool get ok => stages.isNotEmpty && stages.every((s) => s.ok);
  Stage? get failed { for (final s in stages) { if (!s.ok) return s; } return null; }
  int get totalMs => stages.fold(0, (a, s) => a + s.ms);
  String get summary => ok ? '${stages.map((s) => s.name).join(' › ')} · $totalMs ms${proofOfService ? '' : ' (connect only)'}' : '${failed!.name}: ${failed!.detail}';
}

/// Staged reachability checks from this phone, using the OS network stack. A TCP connect alone is NOT proof that a
/// service works (a filter can accept the connection and then reset or drop TLS/HTTP), so each layer is tested separately.
class Reachability {
  static Future<T> _timed<T>(List<Stage> out, String name, Future<T> Function() f, {String Function(T)? detail}) async {
    final sw = Stopwatch()..start();
    try { final v = await f(); out.add(Stage(name, true, sw.elapsedMilliseconds, detail?.call(v) ?? '')); return v; }
    catch (e) { out.add(Stage(name, false, sw.elapsedMilliseconds, _short(e))); rethrow; }
  }
  static String _short(Object e) {
    if (e is TimeoutException) return 'timeout';
    if (e is HandshakeException || e is TlsException) return 'TLS handshake failed';
    if (e is SocketException) { final m = e.osError?.message ?? e.message; return m.isEmpty ? 'connection failed' : m; }
    return e.toString().split('\n').first;
  }

  /// DNS → TCP → TLS → HTTP status line. [okStatus] decides which responses count as "service answered".
  static Future<ReachResult> https(String url, {Duration timeout = const Duration(seconds: 6), InternetAddressType family = InternetAddressType.any,
      bool Function(int status)? okStatus}) async {
    final u = Uri.parse(url); final st = <Stage>[]; final port = u.hasPort ? u.port : 443;
    okStatus ??= (s) => s >= 200 && s < 500;
    try {
      final addrs = await _timed<List<InternetAddress>>(st, 'DNS', () => InternetAddress.lookup(u.host, type: family).timeout(timeout), detail: (a) => a.isEmpty ? 'none' : a.first.address);
      if (addrs.isEmpty) { st[st.length - 1] = Stage('DNS', false, st.last.ms, 'no address'); return ReachResult(url, st); }
      final sock = await _timed(st, 'TCP', () => Socket.connect(addrs.first, port, timeout: timeout));
      final tls = await _timed(st, 'TLS', () => SecureSocket.secure(sock, host: u.host).timeout(timeout));
      final status = await _timed<int>(st, 'HTTP', () async {
        tls.write('GET ${u.path.isEmpty ? '/' : u.path}${u.hasQuery ? '?${u.query}' : ''} HTTP/1.1\r\nHost: ${u.host}\r\nUser-Agent: NEXORA-diagnostics\r\nConnection: close\r\n\r\n');
        final first = await tls.cast<List<int>>().transform(latin1.decoder).first.timeout(timeout);
        final m = RegExp(r'^HTTP/\d\.\d (\d{3})').firstMatch(first);
        if (m == null) throw const FormatException('not an HTTP response');
        final code = int.parse(m.group(1)!);
        if (!okStatus!(code)) throw FormatException('HTTP $code');
        return code;
      }, detail: (c) => '$c');
      tls.destroy();
      return ReachResult(url, st);
    } catch (_) { return ReachResult(url, st); }
  }

  /// DNS → TCP → TLS for protocols that are not HTTP (e.g. FCM's long-lived connection on 5228).
  static Future<ReachResult> tls(String host, int port, {Duration timeout = const Duration(seconds: 6)}) async {
    final st = <Stage>[];
    try {
      final addrs = await _timed<List<InternetAddress>>(st, 'DNS', () => InternetAddress.lookup(host).timeout(timeout), detail: (a) => a.first.address);
      final sock = await _timed(st, 'TCP', () => Socket.connect(addrs.first, port, timeout: timeout));
      final t = await _timed(st, 'TLS', () => SecureSocket.secure(sock, host: host).timeout(timeout));
      t.destroy();
    } catch (_) {}
    return ReachResult('$host:$port', st, proofOfService: false);
  }

  /// Real WebSocket upgrade to the signaling endpoint (uses the real access token, so success means a full 101 handshake).
  static Future<ReachResult> websocket(String wssUrl, {Duration timeout = const Duration(seconds: 8)}) async {
    final st = <Stage>[]; final u = Uri.parse(wssUrl);
    try {
      await _timed<List<InternetAddress>>(st, 'DNS', () => InternetAddress.lookup(u.host).timeout(timeout), detail: (a) => a.first.address);
      final ws = await _timed<WebSocket>(st, 'WSS', () => WebSocket.connect(wssUrl).timeout(timeout), detail: (w) => 'upgraded');
      await ws.close();
    } catch (_) {}
    return ReachResult(u.replace(query: '').toString(), st);
  }
}
