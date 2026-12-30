import 'package:flutter_test/flutter_test.dart';
import 'package:nexora/services/endpoints.dart';
import 'package:nexora/services/reachability.dart';

void main() {
  test('a failed stage is reported as the failure point and the result is not ok', () {
    const r = ReachResult('https://x', [Stage('DNS', true, 5, '1.2.3.4'), Stage('TCP', true, 20), Stage('TLS', false, 6000, 'timeout')]);
    expect(r.ok, isFalse); expect(r.failed!.name, 'TLS'); expect(r.summary, 'TLS: timeout');
  });
  test('all stages passing is ok and summarizes timing', () {
    const r = ReachResult('https://x', [Stage('DNS', true, 5), Stage('TCP', true, 20), Stage('TLS', true, 30), Stage('HTTP', true, 40, '200')]);
    expect(r.ok, isTrue); expect(r.totalMs, 95); expect(r.summary, contains('DNS › TCP › TLS › HTTP'));
  });
  test('connect-only results are labelled as such', () {
    const r = ReachResult('h:5228', [Stage('DNS', true, 1), Stage('TCP', true, 1), Stage('TLS', true, 1)], proofOfService: false);
    expect(r.summary, contains('connect only'));
  });
  test('an empty result is never ok', () { expect(const ReachResult('x', []).ok, isFalse); });
  test('wsUrls derives one secure URL per API endpoint and never http', () async {
    await Endpoints.update({'api_endpoints': ['https://one.example', 'http://evil.example'], 'signaling_endpoints': []});
    final u = Endpoints.wsUrls('T');
    expect(u.every((x) => x.startsWith('wss://') && x.endsWith('/ws?token=T')), isTrue);
    expect(u.any((x) => x.contains('evil')), isFalse);
  });
}
