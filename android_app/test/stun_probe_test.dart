import 'dart:io';
import 'dart:typed_data';
import 'package:flutter_test/flutter_test.dart';
import 'package:nexora/services/stun_probe.dart';

Uint8List _bindingOk(Uint8List req) {
  const magic = 0x2112A442;
  final h = ByteData(20)..setUint16(0, 0x0101)..setUint16(2, 12)..setUint32(4, magic);
  final a = ByteData(12)..setUint16(0, 0x0020)..setUint16(2, 8)..setUint8(5, 1)..setUint16(6, 40000 ^ (magic >> 16))..setUint32(8, 0x7F000001 ^ magic);
  return Uint8List.fromList([...h.buffer.asUint8List(0, 8), ...req.sublist(8, 20), ...a.buffer.asUint8List()]);
}

void main() {
  test('IceUrl.parse handles schemes, ports and transports', () {
    expect(IceUrl.parse('stun:s.example:3478').label, 'udp://s.example:3478');
    expect(IceUrl.parse('turn:t.example:3478?transport=tcp').label, 'tcp://t.example:3478');
    expect(IceUrl.parse('turns:t.example?transport=tcp').label, 'tls://t.example:5349');
    expect(IceUrl.parse('turn:t.example').port, 3478);
  });

  test('binding over UDP against a loopback server', () async {
    final srv = await RawDatagramSocket.bind(InternetAddress.loopbackIPv4, 0);
    srv.listen((e) { if (e == RawSocketEvent.read) { final d = srv.receive(); if (d != null) srv.send(_bindingOk(d.data), d.address, d.port); } });
    final r = await StunProbe.binding('stun:127.0.0.1:${srv.port}');
    srv.close();
    expect(r.ok, isTrue, reason: r.error); expect(r.mapped, '127.0.0.1:40000');
  });

  test('binding over TCP against a loopback server', () async {
    final srv = await ServerSocket.bind(InternetAddress.loopbackIPv4, 0);
    srv.listen((s) => s.listen((d) { s.add(_bindingOk(Uint8List.fromList(d))); }));
    final r = await StunProbe.binding('turn:127.0.0.1:${srv.port}?transport=tcp');
    await srv.close();
    expect(r.ok, isTrue, reason: r.error);
  });

  test('unreachable server yields a failed result, not an exception', () async {
    final r = await StunProbe.binding('stun:127.0.0.1:9', timeout: const Duration(milliseconds: 500));
    expect(r.ok, isFalse); expect(r.error, isNotNull);
  });
}
