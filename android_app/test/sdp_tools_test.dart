import 'package:flutter_test/flutter_test.dart';
import 'package:nexora/services/sdp_tools.dart';

const _sdp = 'v=0\r\nm=audio 9 UDP/TLS/RTP/SAVPF 111 63\r\na=rtpmap:111 opus/48000/2\r\na=fmtp:111 minptime=10;useinbandfec=1\r\n'
    'a=rtpmap:96 VP8/90000\r\na=fmtp:96 max-fr=30\r\n';

void main() {
  test('adds missing Opus parameters and keeps existing ones', () {
    final out = SdpTools.tuneOpus(_sdp);
    expect(out, contains('a=fmtp:111 minptime=10;useinbandfec=1;usedtx=1;stereo=0;maxaveragebitrate=32000'));
  });
  test('does not touch non-Opus fmtp lines', () { expect(SdpTools.tuneOpus(_sdp), contains('a=fmtp:96 max-fr=30\r\n')); });
  test('is idempotent', () { final once = SdpTools.tuneOpus(_sdp); expect(SdpTools.tuneOpus(once), once); });
  test('respects an explicit bitrate cap', () {
    final out = SdpTools.tuneOpus(_sdp.replaceFirst('useinbandfec=1', 'useinbandfec=1;maxaveragebitrate=20000'));
    expect(out, contains('maxaveragebitrate=20000')); expect(out, isNot(contains('maxaveragebitrate=32000')));
  });
  test('SDP without Opus is returned unchanged', () { expect(SdpTools.tuneOpus('v=0\r\n'), 'v=0\r\n'); });
}
