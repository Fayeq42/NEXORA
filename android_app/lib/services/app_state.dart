import 'dart:convert';
import 'package:flutter/material.dart';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import '../screens/dashboard.dart';
import '../screens/login.dart';
import '../screens/welcome.dart';
import 'api.dart';
import 'endpoints.dart';
import 'network_settings.dart';
import 'call_controller.dart';
import 'push_service.dart';

final navigatorKey = GlobalKey<NavigatorState>();

class AppState extends ChangeNotifier {
  static final AppState I = AppState._();
  AppState._();
  static const _s = FlutterSecureStorage();
  Locale locale = const Locale('en');
  Map? me;
  /// Set when the server explicitly ended the session (refresh token rejected/expired). Shown on the sign-in screen.
  bool sessionExpired = false;

  Future<void> loadLocale() async {
    final l = await _s.read(key: 'locale');
    if (l != null) locale = Locale(l);
  }
  Future<void> setLocale(String code) async { locale = Locale(code); await _s.write(key: 'locale', value: code); notifyListeners(); }

  /// True if the stored session is valid. Network errors keep the session (offline start).
  /// True if a stored session exists. If the network or servers are unreachable, the session is KEPT and the cached
  /// profile is used (offline start); only an explicit 401 from NEXORA's server signs the user out.
  Future<bool> loadMe() async {
    if (await Api.access == null && await Api.refreshToken == null) return false;
    try { me = await Api.me(); await _s.write(key: 'me_cache', value: jsonEncode(me)); notifyListeners(); return true; }
    on ApiException catch (e) {
      if (e.status == 0 && await Api.refreshToken != null) {
        final c = await _s.read(key: 'me_cache');
        if (c != null) { me = Map.from(jsonDecode(c)); notifyListeners(); }
        return true;
      }
      if (e.status == 401) sessionExpired = true;
      return false;
    }
  }

  /// Common tail of every successful sign-in (Google or e-mail): profile, signaling socket, push registration, navigation.
  Future<void> afterSignIn(BuildContext c, {bool isNew = false}) async {
    await loadMe(); sessionExpired = false; await startSession();
    if (!c.mounted) return;
    Navigator.of(c).pushAndRemoveUntil(MaterialPageRoute(builder: (_) => isNew ? const AccountCreatedScreen() : const Dashboard()), (_) => false);
  }

  Future<void> refreshMe() async { try { me = await Api.me(); notifyListeners(); } catch (_) {} }

  /// Starts everything that needs a signed-in user: signaling socket + push registration.
  Future<void> startSession() async {
    await CallController.I.start(); PushService.register();
    try { await Endpoints.update(await Api.networkConfig()); } catch (_) {}   // learn alternative endpoints (secure ones only)
  }

  Future<void> signOut() async {
    CallController.I.stop();
    await PushService.unregister();
    await Api.logout();
    await Api.clearTokens();
    await _s.delete(key: 'me_cache');
    me = null; notifyListeners();
    navigatorKey.currentState?.pushAndRemoveUntil(MaterialPageRoute(builder: (_) => const WelcomeScreen()), (_) => false);
  }

  Future<void> deleteAccountAndSignOut() async { await Api.deleteAccount(); await signOut(); }
}
