import 'dart:async';
import 'package:firebase_core/firebase_core.dart';
import 'package:firebase_messaging/firebase_messaging.dart';
import 'package:flutter/foundation.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'api.dart';
import 'native.dart';

const hmsAppId = String.fromEnvironment('HMS_APP_ID');

/// Registers this device with every push provider that is available (or the one the user picked) and tells the server
/// which provider each token belongs to. Delivery of incoming-call alerts is handled natively (NativeBridge.onPush).
/// No provider can wake a phone whose OS blocks background work or whose push service is unreachable: see
/// PUSH_PROVIDER_COMPATIBILITY.md.
class PushService {
  static const _s = FlutterSecureStorage();
  static bool ready = false;                       // Firebase initialised (google-services.json present)
  static String preference = 'auto';               // auto | fcm | hms | unifiedpush
  static final Map<String, String> status = {};    // provider -> ok | fail | none | not_configured | pending
  static final Map<String, String> _tokens = {};   // provider -> token/endpoint known to the server
  static bool _listening = false;

  static Future<void> initFirebase() async {
    try { await Firebase.initializeApp(); ready = true; }
    catch (e) { debugPrint('Firebase not configured (missing google-services.json?): $e'); }
    preference = await _s.read(key: 'push_pref') ?? 'auto';
  }

  static bool _allowed(String p) => preference == 'auto' || preference == p;

  static Future<void> setPreference(String p) async {
    preference = p; await _s.write(key: 'push_pref', value: p);
    for (final e in Map.of(_tokens).entries) {   // forget providers the user switched off
      if (!_allowed(e.key)) { try { await Api.unregisterDevice(e.value); } catch (_) {} _tokens.remove(e.key); status.remove(e.key); }
    }
    await register();
  }

  static Future<void> _send(String provider, String token) async {
    try { await Api.registerDevice(token, provider: provider); _tokens[provider] = token; status[provider] = 'ok'; }
    catch (_) { status[provider] = 'fail'; }
  }

  static Future<void> register() async {
    Native.onPushToken = (provider, token) { if (_allowed(provider)) _send(provider, token); };   // e.g. UnifiedPush endpoint arrives later
    final caps = await Native.pushCapabilities();
    if (_allowed('fcm')) {
      if (!ready) { status['fcm'] = 'not_configured'; }
      else if (caps['gms'] != true) { status['fcm'] = 'none'; }
      else {
        try {
          final m = FirebaseMessaging.instance;
          await m.requestPermission();                                   // Android 13+ notification permission
          final t = await m.getToken().timeout(const Duration(seconds: 15));   // fails/stalls when Google push services are unreachable
          if (t == null) { status['fcm'] = 'fail'; } else { await _send('fcm', t); }
          if (!_listening) { _listening = true; m.onTokenRefresh.listen((t) => _send('fcm', t)); }
        } catch (e) { status['fcm'] = 'fail'; debugPrint('FCM registration failed: $e'); }
      }
    }
    if (_allowed('hms')) {
      if (caps['hms'] != true) { status['hms'] = 'none'; }
      else if (hmsAppId.isEmpty) { status['hms'] = 'not_configured'; }
      else { final t = await Native.registerPush('hms', hmsAppId); if (t != null) { await _send('hms', t); } else { status['hms'] = 'fail'; } }
    }
    if (_allowed('unifiedpush')) {
      final d = List<String>.from(caps['unifiedpush'] ?? const []);
      if (d.isEmpty) { status['unifiedpush'] = 'none'; }
      else { final e = await Native.registerPush('unifiedpush', d.first); if (e != null) { await _send('unifiedpush', e); } else { status['unifiedpush'] = 'pending'; } }
    }
  }

  static Future<void> unregister() async {
    for (final e in Map.of(_tokens).entries) {
      try { await Api.unregisterDevice(e.value); } catch (_) {}
      await Native.unregisterPush(e.key);
    }
    if (ready) { try { await FirebaseMessaging.instance.deleteToken(); } catch (_) {} }
    _tokens.clear(); status.clear();
  }
}
