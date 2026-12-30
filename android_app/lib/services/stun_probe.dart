import 'dart:async';
import 'dart:convert';
import 'dart:io';
import 'dart:math';
import 'dart:typed_data';
import 'package:crypto/crypto.dart';

class ProbeResult {
  final bool ok; final int ms; final String? mapped, relayed, error;
  const ProbeResult(this.ok, this.ms, {this.mapped, this.relayed, this.error});
}

class IceUrl {
  final String scheme, host, proto; final int port;
  const IceUrl(this.scheme, this.host, this.port, this.proto);
  /// 'turns:host:5349?transport=tcp' -> proto tls. Mirrors backend/app/stun.py parse_ice_url.
  static IceUrl parse(String url) {
    final i = url.indexOf(':');
    final scheme = url.substring(0, i);
    final u = Uri.parse('//${url.substring(i + 1)}');
    final transport = (u.queryParameters['transport'] ?? 'udp').toLowerCase();
    return IceUrl(scheme, u.host, u.hasPort ? u.port : (scheme == 'turns' ? 5349 : 3478), scheme == 'turns' ? 'tls' : transport);
  }
  String get label => '$proto://$host:$port';
  bool get isTurn => scheme.startsWith('turn');
}

abstract class _Chan {
  void send(Uint8List b);
  Future<Uint8List> recv(Duration t);
  Future<void> close();
}

class _Udp implements _Chan {
  final RawDatagramSocket s; final InternetAddress addr; final int port; final _q = <Uint8List>[]; Completer<void>? _w;
  _Udp(this.s, this.addr, this.port) {
    s.listen((e) { if (e == RawSocketEvent.read) { final d = s.receive(); if (d != null) { _q.add(d.data); if (!(_w?.isCompleted ?? true)) _w!.complete(); } } });
  }
  @override void send(Uint8List b) { s.send(b, addr, port); }
  @override
  Future<Uint8List> recv(Duration t) async {
    final end = DateTime.now().add(t);
    while (_q.isEmpty) {
      final left = end.difference(DateTime.now());
      if (left.isNegative) throw TimeoutException('no response');
      _w = Completer<void>();
      await _w!.future.timeout(left);
    }
    return _q.removeAt(0);
  }
  @override Future<void> close() async => s.close();
}

class _Stream implements _Chan {
  final Socket s; final _buf = BytesBuilder(); Completer<void>? _w; Object? _err; bool _done = false;
  _Stream(this.s) {
    s.listen((d) { _buf.add(d); _wake(); }, onError: (Object e) { _err = e; _wake(); }, onDone: () { _done = true; _wake(); }, cancelOnError: true);
  }
  void _wake() { if (!(_w?.isCompleted ?? true)) _w!.complete(); }
  @override void send(Uint8List b) { s.add(b); }
  @override
  Future<Uint8List> recv(Duration t) async {
    final end = DateTime.now().add(t);
    while (true) {
      final cur = _buf.toBytes();
      if (cur.length >= 20) {
        final len = ByteData.sublistView(cur).getUint16(2);
        if (cur.length >= 20 + len) { _buf.clear(); _buf.add(cur.sublist(20 + len)); return Uint8List.sublistView(cur, 0, 20 + len); }
      }
      if (_err != null) throw _err!;
      if (_done) throw const SocketException('connection closed');
      final left = end.difference(DateTime.now());
      if (left.isNegative) throw TimeoutException('no response');
      _w = Completer<void>();
      await _w!.future.timeout(left);
    }
  }
  @override Future<void> close() async { try { await s.close(); } catch (_) {} s.destroy(); }
}

/// STUN/TURN reachability checks over UDP, TCP and TLS, using the OS network stack of this phone.
/// Port of backend/app/stun.py (which has executed tests); this Dart port has not been run yet.
class StunProbe {
  static const _magic = 0x2112A442;
  static final _rnd = Random.secure();
  static Uint8List _tx() => Uint8List.fromList(List.generate(12, (_) => _rnd.nextInt(256)));

  static Uint8List _msg(int type, Uint8List tx, [List<int> attrs = const [], int extraLen = 0]) {
    final h = ByteData(20)..setUint16(0, type)..setUint16(2, attrs.length + extraLen)..setUint32(4, _magic);
    final b = BytesBuilder()..add(h.buffer.asUint8List(0, 8))..add(tx)..add(attrs);
    return b.toBytes();
  }
  static List<int> _attr(int t, List<int> v) {
    final h = ByteData(4)..setUint16(0, t)..setUint16(2, v.length);
    return [...h.buffer.asUint8List(), ...v, ...List.filled((4 - v.length % 4) % 4, 0)];
  }
  static ({int type, Uint8List tx, Map<int, List<Uint8List>> attrs}) _parse(Uint8List d) {
    if (d.length < 20) throw const FormatException('short message');
    final bd = ByteData.sublistView(d);
    final len = bd.getUint16(2);
    if (bd.getUint32(4) != _magic || d.length < 20 + len) throw const FormatException('bad header');
    final attrs = <int, List<Uint8List>>{};
    var i = 20;
    while (i + 4 <= 20 + len) {
      final t = bd.getUint16(i), l = bd.getUint16(i + 2);
      if (i + 4 + l > 20 + len) throw const FormatException('bad attribute');
      attrs.putIfAbsent(t, () => []).add(Uint8List.sublistView(d, i + 4, i + 4 + l));
      i += 4 + l + (4 - l % 4) % 4;
    }
    return (type: bd.getUint16(0), tx: Uint8List.sublistView(d, 8, 20), attrs: attrs);
  }
  static String _xorAddr(Uint8List v, Uint8List tx) {
    final bd = ByteData.sublistView(v);
    final port = bd.getUint16(2) ^ (_magic >> 16);
    if (v[1] == 1) { final ip = bd.getUint32(4) ^ _magic; return '${ip >> 24}.${(ip >> 16) & 255}.${(ip >> 8) & 255}.${ip & 255}:$port'; }
    final mask = [...(ByteData(4)..setUint32(0, _magic)).buffer.asUint8List(), ...tx];
    final raw = Uint8List.fromList(List.generate(16, (i) => v[4 + i] ^ mask[i]));
    return '[${InternetAddress.fromRawAddress(raw, type: InternetAddressType.IPv6).address}]:$port';
  }

  static Future<_Chan> _open(IceUrl u, Duration t, InternetAddressType family) async {
    final addrs = await InternetAddress.lookup(u.host, type: family).timeout(t);
    if (addrs.isEmpty) throw const SocketException('no address for this IP family');
    final a = addrs.first;
    if (u.proto == 'udp') {
      return _Udp(await RawDatagramSocket.bind(a.type == InternetAddressType.IPv6 ? InternetAddress.anyIPv6 : InternetAddress.anyIPv4, 0), a, u.port);
    }
    final plain = await Socket.connect(a, u.port, timeout: t);
    return _Stream(u.proto == 'tls' ? await SecureSocket.secure(plain, host: u.host) : plain);   // TLS: verified against the hostname
  }
  static String _short(Object e) => e is TimeoutException ? 'timeout' : e.toString().replaceAll(RegExp(r'\s+'), ' ').split('(').first.trim();

  static Future<ProbeResult> binding(String url, {Duration timeout = const Duration(seconds: 3), InternetAddressType family = InternetAddressType.any}) async {
    final sw = Stopwatch()..start(); _Chan? c;
    try {
      c = await _open(IceUrl.parse(url), timeout, family);
      final tx = _tx(); c.send(_msg(0x0001, tx));
      final r = _parse(await c.recv(timeout));
      if (r.type != 0x0101 || !_same(r.tx, tx)) return ProbeResult(false, sw.elapsedMilliseconds, error: 'unexpected response');
      final m = r.attrs[0x0020]?.first;
      return ProbeResult(true, sw.elapsedMilliseconds, mapped: m == null ? null : _xorAddr(m, tx));
    } catch (e) { return ProbeResult(false, sw.elapsedMilliseconds, error: _short(e)); }
    finally { await c?.close(); }
  }

  static (Uint8List, Uint8List) _authed(int type, List<int> attrs, String user, String realm, String nonce, String pass) {
    final tx = _tx();
    final body = [...attrs, ..._attr(0x0006, utf8.encode(user)), ..._attr(0x0014, utf8.encode(realm)), ..._attr(0x0015, utf8.encode(nonce))];
    final key = md5.convert(utf8.encode('$user:$realm:$pass')).bytes;
    final pre = _msg(type, tx, body, 24);   // header length already includes the 24-byte MESSAGE-INTEGRITY attribute
    final mi = Hmac(sha1, key).convert(pre).bytes;
    return (Uint8List.fromList([...pre, ..._attr(0x0008, mi)]), tx);
  }

  /// Authenticated TURN Allocate with the short-lived credentials from the server; proves credentials + relay work on this transport.
  static Future<ProbeResult> allocate(String url, String user, String pass, {Duration timeout = const Duration(seconds: 4), InternetAddressType family = InternetAddressType.any}) async {
    final sw = Stopwatch()..start(); _Chan? c;
    try {
      c = await _open(IceUrl.parse(url), timeout, family);
      final req = _attr(0x0019, [17, 0, 0, 0]);
      c.send(_msg(0x0003, _tx(), req));
      var r = _parse(await c.recv(timeout));
      if (r.type != 0x0113 || r.attrs[0x0014] == null || r.attrs[0x0015] == null) return ProbeResult(false, sw.elapsedMilliseconds, error: 'no auth challenge');
      final realm = utf8.decode(r.attrs[0x0014]!.first), nonce = utf8.decode(r.attrs[0x0015]!.first);
      final (msg, tx) = _authed(0x0003, req, user, realm, nonce, pass);
      c.send(msg); r = _parse(await c.recv(timeout));
      if (r.type == 0x0113) { final e = r.attrs[0x0009]?.first; return ProbeResult(false, sw.elapsedMilliseconds, error: e == null ? 'TURN error' : 'TURN error ${e[2] * 100 + e[3]}'); }
      if (r.type != 0x0103 || !_same(r.tx, tx)) return ProbeResult(false, sw.elapsedMilliseconds, error: 'unexpected response');
      final rel = r.attrs[0x0016]?.first;
      final out = ProbeResult(true, sw.elapsedMilliseconds, relayed: rel == null ? null : _xorAddr(rel, tx));
      try { final (rm, _) = _authed(0x0004, _attr(0x000D, [0, 0, 0, 0]), user, realm, nonce, pass); c.send(rm); await c.recv(timeout); } catch (_) {}
      return out;
    } catch (e) { return ProbeResult(false, sw.elapsedMilliseconds, error: _short(e)); }
    finally { await c?.close(); }
  }

  static bool _same(Uint8List a, Uint8List b) { if (a.length != b.length) return false; for (var i = 0; i < a.length; i++) { if (a[i] != b[i]) return false; } return true; }
}
