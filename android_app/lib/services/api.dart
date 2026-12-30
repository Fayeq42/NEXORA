import 'dart:async';
import 'dart:convert';
import 'dart:io';
import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:http/http.dart' as http;
import 'endpoints.dart';

/// Kept for source compatibility with V1/V2 code; the active base URL now comes from [Endpoints].
const apiBase = String.fromEnvironment('API_BASE', defaultValue: 'https://api.example.com');
const _store = FlutterSecureStorage();

class ApiException implements Exception {
  final int status; final String detail;
  ApiException(this.status, this.detail);
  @override String toString() => 'ApiException($status, $detail)';
}

enum RefreshOutcome { ok, rejected, unreachable }

class Api {
  static bool lastLoginWasNew = false;
  /// Why the last googleLogin() failed: network | google_unavailable | invalid | server (null if it succeeded).
  static String? lastLoginFailure;
  static bool lastLoginExistingEmailAccount = false;

  static Future<void> saveTokens(Map t) async {
    await _store.write(key: 'access', value: t['access_token']);
    await _store.write(key: 'refresh', value: t['refresh_token']);
  }
  static Future<String?> get access => _store.read(key: 'access');
  static Future<String?> get refreshToken => _store.read(key: 'refresh');
  static Future<void> clearTokens() async { await _store.delete(key: 'access'); await _store.delete(key: 'refresh'); }

  /// Runs [f] against the current endpoint; on a network-level failure moves to the next endpoint and retries
  /// (at most once per configured endpoint). HTTP error statuses are NOT retried.
  static Future<T> _failover<T>(Future<T> Function(String base) f) async {
    for (var i = 0; i < Endpoints.count; i++) {
      try { return await f(Endpoints.base); }
      on IOException { Endpoints.failApi(); }
      on TimeoutException { Endpoints.failApi(); }
      on http.ClientException { Endpoints.failApi(); }
    }
    throw ApiException(0, 'network');
  }

  static Future<http.Response> _send(String method, String path, {Map? body}) async {
    final usedToken = await access;
    Future<http.Response> go(String base) async => http.Response.fromStream(await (http.Request(method, Uri.parse('$base$path'))
      ..headers.addAll({'Authorization': 'Bearer ${await access}', 'Content-Type': 'application/json'})
      ..body = jsonEncode(body ?? {})).send().timeout(const Duration(seconds: 20)));
    var r = await _failover(go);
    if (r.statusCode == 401) {
      final now = await access;
      if (now != null && now != usedToken) { return _failover(go); }   // another request already refreshed: just retry with the new token
      switch (await refreshOutcome()) {
        case RefreshOutcome.ok: r = await _failover(go);
        case RefreshOutcome.rejected: break;                           // session really is over: caller sees 401
        case RefreshOutcome.unreachable: throw ApiException(0, 'network');   // an outage must never look like a logout
      }
    }
    return r;
  }

  static dynamic _ok(http.Response r) {
    if (r.statusCode >= 200 && r.statusCode < 300) return r.body.isEmpty ? null : jsonDecode(r.body);
    String d = 'error';
    try { d = (jsonDecode(r.body)['detail'] ?? 'error').toString(); } catch (_) {}
    throw ApiException(r.statusCode, d);
  }

  static Future<http.Response> _post(String path, Map body) => _failover((b) => http.post(Uri.parse('$b$path'),
      headers: {'Content-Type': 'application/json'}, body: jsonEncode(body)).timeout(const Duration(seconds: 20)));

  /// Refresh goes to NEXORA's own servers (never to Google). Only an explicit 401 from the server ends the session;
  /// timeouts, DNS/TLS failures, 429 and 5xx leave the stored tokens untouched.
  static Future<RefreshOutcome>? _refreshing;
  /// Single-flight: parallel requests that all hit an expired token share ONE refresh call. Without this, the second call would
  /// replay a rotated refresh token and the server's reuse detection would (rightly) end the session.
  static Future<RefreshOutcome> refreshOutcome() => _refreshing ??= _doRefresh().whenComplete(() => _refreshing = null);

  static Future<RefreshOutcome> _doRefresh() async {
    final rt = await _store.read(key: 'refresh');
    if (rt == null) return RefreshOutcome.rejected;
    try {
      final r = await _post('/auth/refresh', {'refresh_token': rt});
      if (r.statusCode == 200) { await saveTokens(jsonDecode(r.body)); return RefreshOutcome.ok; }
      if (r.statusCode == 401) { await clearTokens(); return RefreshOutcome.rejected; }
      return RefreshOutcome.unreachable;
    } catch (_) { return RefreshOutcome.unreachable; }
  }
  static Future<bool> _refresh() async => (await refreshOutcome()) == RefreshOutcome.ok;
  static Future<bool> refreshTokens() => _refresh();

  static Future<bool> googleLogin(String idToken) async {
    lastLoginFailure = null; lastLoginExistingEmailAccount = false;
    http.Response r;
    try { r = await _post('/auth/google', {'id_token': idToken}); } on ApiException { lastLoginFailure = 'network'; return false; }
    if (r.statusCode != 200) {
      lastLoginFailure = r.statusCode == 503 ? 'google_unavailable' : (r.statusCode == 401 ? 'invalid' : 'server');
      return false;
    }
    final j = jsonDecode(r.body);
    lastLoginWasNew = j['is_new'] == true; lastLoginExistingEmailAccount = j['existing_email_account'] == true;
    await saveTokens(j);
    return true;
  }

  // ---- e-mail + password (optional second sign-in method) ----
  static Future<void> emailRegister(String email, String password, String name, String lang) async =>
      _ok(await _post('/auth/email/register', {'email': email, 'password': password, 'display_name': name, 'lang': lang}));
  static Future<void> emailResend(String email, String lang) async => _ok(await _post('/auth/email/resend', {'email': email, 'lang': lang}));
  static Future<void> emailVerify(String token) async => _ok(await _post('/auth/email/verify', {'token': token}));
  /// Throws ApiException: 401 invalid_credentials, 403 email_not_verified, 429 throttled, 0 network.
  static Future<void> emailLogin(String email, String password) async {
    final r = await _post('/auth/email/login', {'email': email, 'password': password, 'label': 'Android'});
    final j = _ok(r); await saveTokens(j); lastLoginWasNew = false;
  }
  static Future<void> forgotPassword(String email, String lang) async => _ok(await _post('/auth/password/forgot', {'email': email, 'lang': lang}));
  static Future<void> resetPassword(String token, String newPassword) async => _ok(await _post('/auth/password/reset', {'token': token, 'new_password': newPassword}));
  static Future<void> changePassword(String current, String next) async { final j = _ok(await _send('POST', '/auth/password/change', body: {'current_password': current, 'new_password': next, 'label': 'Android'})); await saveTokens(j); }
  static Future<Map> myAuth() async => _ok(await _send('GET', '/me/auth'));
  static Future<void> linkPassword(String googleIdToken, String email, String password, String lang) async =>
      _ok(await _send('POST', '/auth/link/password', body: {'google_id_token': googleIdToken, 'email': email, 'password': password, 'lang': lang}));
  static Future<void> linkGoogle(String idToken, String password) async => _ok(await _send('POST', '/auth/link/google', body: {'id_token': idToken, 'password': password}));
  static Future<List> sessions() async => _ok(await _send('GET', '/auth/sessions'));
  static Future<void> revokeSession(String id) async => _ok(await _send('DELETE', '/auth/sessions/$id'));
  static Future<void> logoutAll() async => _ok(await _send('POST', '/auth/logout-all'));
  static Future<void> sendTestEmail() async => _ok(await _send('POST', '/me/email/test'));
  /// Single-use WebSocket ticket, so access tokens never appear in URLs.
  static Future<String> wsTicket() async => _ok(await _send('POST', '/auth/ws-ticket'))['ticket'];

  static Future<List> search(String q) async => _ok(await _send('GET', '/users/search?q=${Uri.encodeQueryComponent(q)}'));
  static Future<List> history() async => _ok(await _send('GET', '/calls/history'));
  static Future<List> iceServers() async => _ok(await _send('GET', '/calls/turn-credentials'))['ice_servers'];
  static Future<Map> networkConfig() async => _ok(await _send('GET', '/network/config'));
  static Future<Map> testPush() async => _ok(await _send('POST', '/devices/test-push'));
  static Future<void> sendReport(Map report) async => _ok(await _send('POST', '/network/report', body: report));

  static Future<Map> me() async => _ok(await _send('GET', '/me'));
  static Future<Map> updateMe({String? username, String? displayName, String? status}) async => _ok(await _send('PATCH', '/me', body: {
        if (username != null) 'username': username, if (displayName != null) 'display_name': displayName, if (status != null) 'status': status}));
  static Future<Map> uploadAvatar(String path) async {
    Future<http.Response> go(String base) async {
      final req = http.MultipartRequest('POST', Uri.parse('$base/me/avatar'))
        ..headers['Authorization'] = 'Bearer ${await access}'
        ..files.add(await http.MultipartFile.fromPath('file', path));
      return http.Response.fromStream(await req.send().timeout(const Duration(seconds: 60)));
    }
    var r = await _failover(go);
    if (r.statusCode == 401 && await _refresh()) r = await _failover(go);
    return _ok(r);
  }
  static Future<Map> privacy() async => _ok(await _send('GET', '/me/privacy'));
  static Future<Map> setPrivacy(Map body) async => _ok(await _send('PATCH', '/me/privacy', body: body));
  static Future<Map> userDetails(String u) async => _ok(await _send('GET', '/users/$u'));
  static Future<List> contacts() async => _ok(await _send('GET', '/contacts'));
  static Future<void> addContact(String u) async => _ok(await _send('POST', '/contacts/$u'));
  static Future<void> removeContact(String u) async => _ok(await _send('DELETE', '/contacts/$u'));
  static Future<List> blocks() async => _ok(await _send('GET', '/blocks'));
  static Future<void> block(String u) async => _ok(await _send('POST', '/blocks/$u'));
  static Future<void> unblock(String u) async => _ok(await _send('DELETE', '/blocks/$u'));
  static Future<void> registerDevice(String t, {String provider = 'fcm'}) async => _ok(await _send('POST', '/devices', body: {'fcm_token': t, 'provider': provider}));
  static Future<List> devices() async => _ok(await _send('GET', '/devices'));
  static Future<void> unregisterDevice(String t) async => _ok(await _send('DELETE', '/devices', body: {'fcm_token': t}));
  static Future<void> deleteAccount() async => _ok(await _send('DELETE', '/me'));
  static Future<void> logout() async {
    final rt = await refreshToken;
    if (rt == null) return;
    try { await _post('/auth/logout', {'refresh_token': rt}); } catch (_) {}
  }
  /// Round-trip time to the currently selected API endpoint in ms.
  static Future<int> health() async {
    final sw = Stopwatch()..start();
    final r = await _failover((b) => http.get(Uri.parse('$b/healthz')).timeout(const Duration(seconds: 8)));
    if (r.statusCode != 200) throw ApiException(r.statusCode, 'health');
    return sw.elapsedMilliseconds;
  }
  static String? mediaUrl(String? u) => u == null || u.isEmpty ? null : (u.startsWith('/') ? '${Endpoints.base}$u' : u);
}
