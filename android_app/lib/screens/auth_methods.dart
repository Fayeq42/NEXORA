import 'package:flutter/material.dart';
import 'package:google_sign_in/google_sign_in.dart';
import '../core/strings.dart';
import '../core/theme.dart';
import '../core/widgets.dart';
import '../services/api.dart';
import '../services/app_state.dart';
import 'email_auth.dart';

const _webClientId = String.fromEnvironment('GOOGLE_WEB_CLIENT_ID');

/// Sign-in methods, account linking, password change and signed-in devices.
/// Linking always re-authenticates with the EXISTING method; accounts are never merged by e-mail address.
class AuthMethodsScreen extends StatefulWidget { const AuthMethodsScreen({super.key}); @override State<AuthMethodsScreen> createState() => _A(); }
class _A extends State<AuthMethodsScreen> {
  late Future<List> f = Future.wait([Api.myAuth(), Api.sessions()]);
  void _reload() => setState(() => f = Future.wait([Api.myAuth(), Api.sessions()]));

  /// Forces the Google account chooser (fresh proof of possession) and returns a fresh ID token.
  Future<String?> _freshGoogleToken() async {
    final g = GoogleSignIn(scopes: ['email'], serverClientId: _webClientId.isEmpty ? null : _webClientId);
    await g.signOut();
    final acct = await g.signIn(); if (acct == null) return null;
    await acct.clearAuthCache();
    return (await acct.authentication).idToken;
  }

  Future<Map<String, String>?> _ask(String title, List<String> fields, {List<bool> secret = const []}) async {
    final ctl = [for (final _ in fields) TextEditingController()];
    final ok = await showDialog<bool>(context: context, builder: (d) => AlertDialog(title: Text(title), content: Column(mainAxisSize: MainAxisSize.min, children: [
      for (var i = 0; i < fields.length; i++) TextField(controller: ctl[i], obscureText: i < secret.length && secret[i], textDirection: TextDirection.ltr, autocorrect: false, decoration: InputDecoration(labelText: context.tr(fields[i])))]),
      actions: [TextButton(onPressed: () => Navigator.pop(d, false), child: Text(context.tr('cancel'))), TextButton(onPressed: () => Navigator.pop(d, true), child: Text(context.tr('confirm')))]));
    final out = ok == true ? {for (var i = 0; i < fields.length; i++) fields[i]: ctl[i].text} : null;
    for (final x in ctl) { x.dispose(); }
    return out;
  }

  String _lang() => Localizations.localeOf(context).languageCode;
  void _fail(Object e) { if (mounted) snack(context, context.tr(e is ApiException && e.detail.contains('google_account_in_use') ? 'google_in_use' : (e is ApiException && e.status == 401 ? 'wrong_password' : authErrorKey(e)))); }

  Future<void> _linkEmail() async {
    final v = await _ask(context.tr('link_email'), ['email', 'password'], secret: [false, true]); if (v == null) return;
    try {
      final t = await _freshGoogleToken(); if (t == null) return;
      await Api.linkPassword(t, v['email']!.trim(), v['password']!, _lang()); if (mounted) { snack(context, context.tr('link_done')); _reload(); }
    } catch (e) { _fail(e); }
  }
  Future<void> _linkGoogle() async {
    final v = await _ask(context.tr('link_google'), ['password'], secret: [true]); if (v == null) return;
    try { final t = await _freshGoogleToken(); if (t == null) return; await Api.linkGoogle(t, v['password']!); if (mounted) _reload(); } catch (e) { _fail(e); }
  }
  Future<void> _changePw() async {
    final v = await _ask(context.tr('change_password'), ['current_password', 'new_password'], secret: [true, true]); if (v == null) return;
    try { await Api.changePassword(v['current_password']!, v['new_password']!); if (mounted) { snack(context, context.tr('password_changed')); _reload(); } } catch (e) { _fail(e); }
  }
  Future<void> _testMail() async { if (await guarded(context, () async { await Api.sendTestEmail(); return true; }) == true && mounted) snack(context, context.tr('test_email_sent')); }

  @override
  Widget build(BuildContext c) => Scaffold(appBar: AppBar(title: Text(c.tr('methods_title'))), body: NexoraBackground(child: FutureBuilder<List>(future: f, builder: (_, s) {
        if (s.connectionState != ConnectionState.done) return const Center(child: CircularProgressIndicator());
        if (s.hasError) return ErrorRetry(message: errorText(c, s.error!), onRetry: _reload);
        final m = s.data![0] as Map, sess = s.data![1] as List; final pw = m['password'] == true, g = m['google'] == true;
        return ListView(children: [
          ListTile(leading: const Icon(Icons.account_circle), title: Text(c.tr('method_google')), subtitle: Text(c.tr(g ? 'method_on' : 'method_off')),
              trailing: g ? const Icon(Icons.check_circle, color: success) : null),
          ListTile(leading: const Icon(Icons.alternate_email), title: Text(c.tr('method_email')), subtitle: Text(pw ? '${m['email_masked']} · ${c.tr(m['email_verified'] == true ? 'method_on' : 'method_off')}' : c.tr('method_off')),
              trailing: pw && m['email_verified'] == true ? const Icon(Icons.check_circle, color: success) : null),
          if (!pw) ListTile(leading: const Icon(Icons.add_link), title: Text(c.tr('link_email')), subtitle: Text(c.tr('link_email_sub')), onTap: _linkEmail),
          if (pw && !g) ListTile(leading: const Icon(Icons.add_link), title: Text(c.tr('link_google')), subtitle: Text(c.tr('link_google_sub')), onTap: _linkGoogle),
          if (pw) ListTile(leading: const Icon(Icons.password), title: Text(c.tr('change_password')), onTap: _changePw),
          if (pw && m['email_verified'] == true) ListTile(leading: const Icon(Icons.forward_to_inbox), title: Text(c.tr('test_email')), subtitle: Text(c.tr('test_email_sub')), onTap: _testMail),
          Padding(padding: const EdgeInsets.all(16), child: Text(c.tr('email_note_net'), style: const TextStyle(fontSize: 12, color: Colors.white60))),
          const Divider(),
          Padding(padding: const EdgeInsets.fromLTRB(16, 8, 16, 0), child: Text(c.tr('devices_sessions'), style: Theme.of(c).textTheme.titleSmall)),
          for (final x in sess) ListTile(leading: Icon(x['current'] == true ? Icons.smartphone : Icons.devices_other), title: Text('${(x['label'] ?? '').toString().isEmpty ? 'Android' : x['label']}${x['current'] == true ? ' · ${c.tr('this_device')}' : ''}'),
              subtitle: Text(x['last_used_at'] == null ? '' : fmtTime(x['last_used_at']), textDirection: TextDirection.ltr),
              trailing: x['current'] == true ? null : TextButton(child: Text(c.tr('sign_out_device')), onPressed: () async { if (await guarded(c, () async { await Api.revokeSession(x['id']); return true; }) == true) _reload(); })),
          ListTile(leading: const Icon(Icons.logout, color: danger), title: Text(c.tr('sign_out_all'), style: const TextStyle(color: danger)),
              onTap: () async { if (await guarded(c, () async { await Api.logoutAll(); return true; }) == true) AppState.I.signOut(); }),
        ]);
      })));
}
