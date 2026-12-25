import 'package:flutter_test/flutter_test.dart';
import 'package:nexora/services/endpoints.dart';

void main() {
  test('server-provided endpoints must be secure', () {
    expect(Endpoints.clean(['https://a.example/', 'http://evil.example', ' https://b.example ']), ['https://a.example', 'https://b.example']);
    expect(Endpoints.clean(['wss://a.example/ws', 'ws://x.example/ws'], ws: true), ['wss://a.example/ws']);
  });
  test('failover rotates through endpoints and wraps', () async {
    await Endpoints.update({'api_endpoints': ['https://one.example', 'https://two.example'], 'signaling_endpoints': []});
    final seen = <String>{Endpoints.base};
    for (var i = 0; i < Endpoints.count; i++) { Endpoints.failApi(); seen.add(Endpoints.base); }
    expect(seen.length, Endpoints.count); expect(Endpoints.count, greaterThanOrEqualTo(3));
  });
  test('wsUrl derives wss from the current https base and carries the token', () {
    expect(Endpoints.wsUrl('T'), allOf(startsWith('wss://'), endsWith('/ws?token=T')));
  });
}
