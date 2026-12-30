import 'package:flutter_secure_storage/flutter_secure_storage.dart';

class NetworkSettings {
  static const _s = FlutterSecureStorage();
  /// false = "automatic" (direct if possible, relay otherwise, and relay fallback on failure); true = always relay.
  static bool relayOnly = false;

  static Future<void> load() async { relayOnly = (await _s.read(key: 'relay_only')) == '1'; }
  static Future<void> setRelayOnly(bool v) async { relayOnly = v; await _s.write(key: 'relay_only', value: v ? '1' : '0'); }

  static Map<String, dynamic> iceConfiguration(List servers, {bool relay = false}) => {
        'iceServers': servers,
        'sdpSemantics': 'unified-plan',
        'iceTransportPolicy': relay ? 'relay' : 'all',
        'bundlePolicy': 'max-bundle',
        'rtcpMuxPolicy': 'require',
        'iceCandidatePoolSize': 2,
        'continualGatheringPolicy': 'gather_continually',   // keeps gathering so network switches can find new paths
      };
}
