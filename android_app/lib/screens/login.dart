import 'dart:async';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:google_sign_in/google_sign_in.dart';
import '../core/strings.dart';
import '../core/theme.dart';
import '../core/widgets.dart';
import '../services/api.dart';
import '../services/app_state.dart';
import '../services/endpoints.dart';
import '../services/reachability.dart';
import 'dashboard.dart';
import 'email_auth.dart';
import 'diagnostics.dart';

/// serverClientId must be the WEB OAuth client ID from Google Cloud (see docs/google_auth.md).
const _webClientId = String.fromEnvironment('GOOGLE_WEB_CLIENT_ID');

class LoginScreen extends StatefulWidget { const LoginScreen({super.key}); @override State<LoginScreen> createState() => _L(); }
class _L extends State<LoginScreen> {
  bool busy = false, checking = false;
  String? failure;                 // key of the explanation shown to the user
  List<ReachResult> probe = [];    // staged checks run AFTER a failure, to tell "Google unreachable" from "our server unreachable"
  int _attempt = 0;                // lets "Cancel" ignore a late result

  static const _googleProbe = 'https://accounts.google.com/.well-known/openid-configuration';

  Future<void> _login() async {
    final me = ++_attempt;
    setState(() { busy = true; failure = null; probe = []; });
    String? fail;
    try {
      // Google's own account picker can hang when Google is unreachable, so the wait is bounded and cancellable.
      final acct = await GoogleSignIn(scopes: ['email'], serverClientId: _webClientId.isEmpty ? null : _webClientId).signIn().timeout(const Duration(seconds: 60));
      if (me != _attempt) return;
      if (acct == null) { setState(() => busy = false); return; }        // user closed the account picker
      final idToken = (await acct.authentication).idToken;
      if (idToken == null) throw PlatformException(code: 'no_id_token');
      if (!await Api.googleLogin(idToken)) {
        fail = switch (Api.lastLoginFailure) { 'network' => 'login_err_api', 'google_unavailable' => 'login_err_server_google', 'invalid' => 'login_err_rejected', _ => 'login_err_server' };
      } else {
        await AppState.I.loadMe(); AppState.I.sessionExpired = false;
        await AppState.I.startSession();
        if (!mounted || me != _attempt) return;
        if (Api.lastLoginWasNew && Api.lastLoginExistingEmailAccount) {   // never merged automatically: explain how to get ONE account
          await showDialog(context: context, builder: (d) => AlertDialog(content: Text(context.tr('existing_email_hint')), actions: [TextButton(onPressed: () => Navigator.pop(d), child: Text(context.tr('cancel_ok')))]));
          if (!mounted) return;
        }
        final next = Api.lastLoginWasNew ? const AccountCreatedScreen() : const Dashboard();
        Navigator.of(context).pushAndRemoveUntil(MaterialPageRoute(builder: (_) => next), (_) => false);
        return;
      }
    } on TimeoutException { fail = 'login_err_google_timeout'; }
    on PlatformException catch (e) {
      final m = '${e.code} ${e.message}';
      fail = e.code == 'sign_in_canceled' ? null : e.code == 'network_error' || m.contains('ApiException: 7') ? 'login_err_google_network'
          : m.contains('ApiException: 10') ? 'login_err_config' : 'login_err_unknown';
    } catch (_) { fail = 'login_err_unknown'; }
    if (!mounted || me != _attempt) return;
    setState(() { busy = false; failure = fail; });
    if (fail != null) _diagnose(me);
  }

  /// After a failure: is it Google, our server, or both? Staged results make the answer evidence-based.
  Future<void> _diagnose(int me) async {
    setState(() => checking = true);
    final r = await Future.wait([Reachability.https(_googleProbe), Reachability.https('${Endpoints.base}/healthz', okStatus: (s) => s == 200)]);
    if (mounted && me == _attempt) setState(() { probe = r; checking = false; });
  }

  void _cancel() { _attempt++; setState(() { busy = false; failure = null; }); }

  String _verdict(BuildContext c) {
    if (probe.length < 2) return '';
    final g = probe[0].ok, a = probe[1].ok;
    return c.tr(g && a ? 'login_diag_both_up' : (!g && a ? 'login_diag_google_down' : (g && !a ? 'login_diag_api_down' : 'login_diag_both_down')));
  }

  @override
  Widget build(BuildContext c) => Scaffold(appBar: AppBar(), body: NexoraBackground(child: SafeArea(child: ListView(padding: const EdgeInsets.all(28), children: [
        const SizedBox(height: 24), const Center(child: NexoraLogo(size: 90)), const SizedBox(height: 24),
        Text(c.tr('login_title'), style: Theme.of(c).textTheme.headlineMedium, textAlign: TextAlign.center),
        const SizedBox(height: 8),
        Text(c.tr('login_hint'), textAlign: TextAlign.center, style: const TextStyle(color: Colors.white70)),
        if (AppState.I.sessionExpired) Padding(padding: const EdgeInsets.only(top: 16), child: Text(c.tr('session_expired'), textAlign: TextAlign.center, style: const TextStyle(color: Colors.amber))),
        const SizedBox(height: 32),
        PrimaryButton(label: busy ? c.tr('signing_in') : c.tr('continue_google'), icon: Icons.account_circle, busy: busy, onPressed: _login),
        if (busy) TextButton(onPressed: _cancel, child: Text(c.tr('cancel'))),
        const SizedBox(height: 12),
        Row(children: [const Expanded(child: Divider()), Padding(padding: const EdgeInsets.symmetric(horizontal: 12), child: Text(c.tr('or_divider'), style: const TextStyle(color: Colors.white60))), const Expanded(child: Divider())]),
        const SizedBox(height: 12),
        OutlinedButton.icon(onPressed: busy ? null : () => Navigator.of(c).push(MaterialPageRoute(builder: (_) => const EmailAuthScreen())), icon: const Icon(Icons.alternate_email), label: Text(c.tr('continue_email')),
            style: OutlinedButton.styleFrom(minimumSize: const Size.fromHeight(52))),
        if (failure != null) Card(color: navy2, margin: const EdgeInsets.only(top: 16), child: Padding(padding: const EdgeInsets.all(14), child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Text(c.tr(failure!), style: const TextStyle(color: danger)),
          const SizedBox(height: 8),
          if (checking) Row(children: [const SizedBox(width: 16, height: 16, child: CircularProgressIndicator(strokeWidth: 2)), const SizedBox(width: 8), Text(c.tr('diag_running'))])
          else if (probe.length == 2) ...[
            Text(_verdict(c)),
            const SizedBox(height: 8),
            Text('Google: ${probe[0].summary}', textDirection: TextDirection.ltr, style: const TextStyle(fontSize: 12, color: Colors.white60)),
            Text('NEXORA: ${probe[1].summary}', textDirection: TextDirection.ltr, style: const TextStyle(fontSize: 12, color: Colors.white60)),
          ],
          const SizedBox(height: 8),
          Text(c.tr('login_offline_note'), style: const TextStyle(fontSize: 12, color: Colors.white60)),
          const SizedBox(height: 8),
          Wrap(spacing: 8, children: [
            OutlinedButton(onPressed: busy ? null : _login, child: Text(c.tr('retry'))),
            OutlinedButton(onPressed: () => Navigator.of(c).push(MaterialPageRoute(builder: (_) => const DiagnosticsScreen(signedOut: true))), child: Text(c.tr('diagnostics'))),
          ]),
        ]))),
        const SizedBox(height: 24),
      ]))));
}

class AccountCreatedScreen extends StatelessWidget {
  const AccountCreatedScreen({super.key});
  @override
  Widget build(BuildContext c) {
    final me = AppState.I.me ?? {};
    return Scaffold(body: NexoraBackground(child: SafeArea(child: Padding(padding: const EdgeInsets.all(28), child: Column(children: [
      const Spacer(), Avatar(url: me['avatar_url'], name: '${me['display_name'] ?? ''}', radius: 48), const SizedBox(height: 20),
      Icon(Icons.check_circle, color: success, size: 36), const SizedBox(height: 8),
      Text(c.tr('account_created'), style: Theme.of(c).textTheme.headlineSmall),
      const SizedBox(height: 8),
      Text(c.tr('welcome_user', {'name': ('${me['display_name'] ?? ''}').isEmpty ? '@${me['username'] ?? ''}' : '${me['display_name']}'}), style: const TextStyle(fontSize: 18)),
      const SizedBox(height: 12),
      Text(c.tr('account_created_sub'), textAlign: TextAlign.center, style: const TextStyle(color: Colors.white70)),
      const Spacer(),
      PrimaryButton(label: c.tr('continue'), onPressed: () => Navigator.of(c).pushReplacement(MaterialPageRoute(builder: (_) => const UsernameSetupScreen()))),
    ])))));
  }
}

class UsernameSetupScreen extends StatefulWidget { const UsernameSetupScreen({super.key}); @override State<UsernameSetupScreen> createState() => _U(); }
class _U extends State<UsernameSetupScreen> {
  late final TextEditingController ctl = TextEditingController(text: '${AppState.I.me?['username'] ?? ''}');
  bool busy = false; String? error;
  static final _re = RegExp(r'^[a-z0-9_]{3,32}$');

  void _done() => Navigator.of(context).pushAndRemoveUntil(MaterialPageRoute(builder: (_) => const Dashboard()), (_) => false);

  Future<void> _save() async {
    final v = ctl.text.trim().toLowerCase().replaceFirst('@', '');
    if (!_re.hasMatch(v)) { setState(() => error = context.tr('username_invalid')); return; }
    setState(() { busy = true; error = null; });
    try { await Api.updateMe(username: v); await AppState.I.refreshMe(); _done(); }
    on ApiException catch (e) {
      if (mounted) setState(() { busy = false; error = e.status == 409 ? context.tr('username_taken') : (e.status == 422 ? context.tr('username_invalid') : errorText(context, e)); });
    }
  }

  @override
  Widget build(BuildContext c) => Scaffold(body: NexoraBackground(child: SafeArea(child: Padding(padding: const EdgeInsets.all(28), child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
    const Spacer(), Text(c.tr('username_setup'), style: Theme.of(c).textTheme.headlineSmall, textAlign: TextAlign.center), const SizedBox(height: 20),
    TextField(controller: ctl, textDirection: TextDirection.ltr, autocorrect: false, decoration: InputDecoration(prefixText: '@', errorText: error, helperText: c.tr('username_hint'), helperMaxLines: 2)),
    const SizedBox(height: 20),
    PrimaryButton(label: c.tr('save'), icon: Icons.check, busy: busy, onPressed: _save),
    TextButton(onPressed: busy ? null : _done, child: Text(c.tr('keep_username', {'u': '@${AppState.I.me?['username'] ?? ''}'}))),
    const Spacer(flex: 2),
  ])))));
}
