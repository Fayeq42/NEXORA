import 'package:flutter/services.dart';

/// Thin wrapper over the Kotlin side (Telecom, notifications, audio routing). Every call is
/// best-effort: on non-Android/test environments they silently do nothing.
class Native {
  static const _c = MethodChannel('nexora/native');
  /// Set by PushService: called when a provider (e.g. UnifiedPush) delivers a new endpoint/token.
  static void Function(String provider, String token)? onPushToken;

  static void init({required void Function(Map) onAction, required void Function(Map) onEnded, required void Function(List<String>) onRoutes}) {
    _c.setMethodCallHandler((call) async {
      final a = call.arguments is Map ? Map.from(call.arguments as Map) : <dynamic, dynamic>{};
      switch (call.method) {
        case 'onNativeAction': onAction(a); break;
        case 'onNativeCallEnded': onEnded(a); break;
        case 'onAudioRoutesChanged': onRoutes(List<String>.from(a['routes'] ?? const [])); break;
        case 'onPushToken': onPushToken?.call('${a['provider']}', '${a['token']}'); break;
      }
    });
  }

  static Future<T?> _try<T>(String m, [Object? args]) async {
    try { return await _c.invokeMethod<T>(m, args); } on PlatformException { return null; } on MissingPluginException { return null; }
  }

  static Future<Map?> pendingAction() async { final r = await _try<Map>('getPendingAction'); return r == null ? null : Map.from(r); }
  static Future<void> showIncoming(Map<String, String> info) => _try('showIncoming', info);
  static Future<void> dismissIncoming(String id) => _try('dismissIncoming', {'call_id': id});
  static Future<void> callAnswered(String id, String name) => _try('callAnswered', {'call_id': id, 'name': name});
  static Future<bool> startOutgoing(String id, String username, String name, String kind) async =>
      await _try<bool>('startOutgoing', {'call_id': id, 'username': username, 'name': name, 'kind': kind}) ?? false;
  static Future<void> endCall(String id) => _try('endCall', {'call_id': id});
  static Future<void> showMissed(String id, String name, String username) => _try('showMissed', {'call_id': id, 'name': name, 'username': username});
  static Future<List<String>> audioRoutes() async => List<String>.from(await _try<List>('getAudioRoutes') ?? const ['earpiece', 'speaker']);
  static Future<bool> setAudioRoute(String r) async => await _try<bool>('setAudioRoute', {'route': r}) ?? false;
  static Future<void> resetAudio() => _try('resetAudio');
  static Future<void> clearLockScreenFlags() => _try('clearLockScreenFlags');
  static Future<bool> canUseFullScreenIntent() async => await _try<bool>('canUseFullScreenIntent') ?? true;
  static Future<void> openFullScreenIntentSettings() => _try('openFullScreenIntentSettings');
  static Future<bool> tokenChanged() async => await _try<bool>('tokenChanged') ?? false;
  static Future<bool> startCallService(String id, String name, bool video) async => await _try<bool>('startCallService', {'call_id': id, 'name': name, 'video': video}) ?? false;
  static Future<void> stopCallService() => _try('stopCallService');
  static Future<Map> powerInfo() async { final r = await _try<Map>('powerInfo'); return r == null ? {} : Map.from(r); }
  static Future<void> openBatterySettings() => _try('openBatterySettings');
  static Future<int> lastPushTestAt() async => await _try<int>('lastPushTestAt') ?? 0;
  /// {gms: bool, hms: bool, unifiedpush: [distributor package names]} detected on this phone.
  static Future<Map> pushCapabilities() async { final r = await _try<Map>('pushCapabilities'); return r == null ? {} : Map.from(r); }
  /// Registers with a native push provider; returns the token/endpoint if available immediately, else null.
  static Future<String?> registerPush(String provider, String arg) => _try<String>('registerPush', {'provider': provider, 'arg': arg});
  static Future<void> unregisterPush(String provider) => _try('unregisterPush', {'provider': provider});
}
