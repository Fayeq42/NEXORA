/// Small, standards-based SDP adjustments (Opus fmtp parameters from RFC 7587). Pure functions so they are unit-testable.
class SdpTools {
  /// Adds in-band FEC, DTX, mono and a 32 kbit/s cap to Opus unless already specified. Voice stays intelligible on weak links.
  static String tuneOpus(String sdp) {
    final ids = RegExp(r'a=rtpmap:(\d+) opus/48000', caseSensitive: false).allMatches(sdp).map((m) => m.group(1)!).toSet();
    if (ids.isEmpty) return sdp;
    const wanted = {'useinbandfec': '1', 'usedtx': '1', 'stereo': '0', 'maxaveragebitrate': '32000'};
    return sdp.replaceAllMapped(RegExp(r'^a=fmtp:(\d+) ([^\r\n]*)$', multiLine: true), (m) {
      if (!ids.contains(m.group(1))) return m.group(0)!;
      final params = m.group(2)!;
      final have = params.split(';').map((p) => p.split('=').first.trim()).toSet();
      final add = wanted.entries.where((e) => !have.contains(e.key)).map((e) => '${e.key}=${e.value}');
      return 'a=fmtp:${m.group(1)} ${[params, ...add].where((p) => p.isNotEmpty).join(';')}';
    });
  }
}
