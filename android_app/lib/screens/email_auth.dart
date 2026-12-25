import 'dart:async';
import 'package:flutter/material.dart';
import '../core/strings.dart';
import '../core/theme.dart';
import '../core/widgets.dart';
import '../services/api.dart';
import '../services/app_state.dart';

final _emailRe = RegExp(r'^[^@\s]+@[^@\s]+\.[^@\s]{2,}$');
String _lang(BuildContext c) => Localizations.localeOf(c).languageCode;

/// Maps API failures to a user-facing explanation key. Never reveals whether an address is registered.
String authErrorKey(Object e) {
  if (e is! ApiException) return 'error_generic';
  if (e.status == 0) return 'err_email_server';
  if (e.status == 401) return 'err_credentials';
  if (e.status == 403) return 'err_unverified';
  if (e.status == 429) return 'err_throttled';
  if (e.status == 422) return e.detail.contains('weak_password') ? 'password_weak' : 'email_invalid';
  return 'error_generic';
}

class EmailAuthScreen extends StatefulWidget { final bool startRegister; const EmailAuthScreen({super.key, this.startRegister = false}); @override State<EmailAuthScreen> createState() => _E(); }
class _E extends State<EmailAuthScreen> {
  late bool register = widget.startRegister;
  final email = TextEditingController(), pass = TextEditingController(), name = TextEditingController();
  bool busy = false; String? error;

  @override
  void dispose() { email.dispose(); pass.dispose(); name.dispose(); super.dispose(); }

  Future<void> _submit() async {
    final e = email.text.trim();
    if (!_emailRe.hasMatch(e)) { setState(() => error = 'email_invalid'); return; }
    if (register && pass.text.length < 10) { setState(() => error = 'password_weak'); return; }
    setState(() { busy = true; error = null; });
    try {
      if (register) {
        await Api.emailRegister(e, pass.text, name.text.trim(), _lang(context));
        if (mounted) Navigator.of(context).push(MaterialPageRoute(builder: (_) => CheckEmailScreen(email: e, password: pass.text, fromRegistration: true)));
      } else {
        await Api.emailLogin(e, pass.text);
        if (mounted) await AppState.I.afterSignIn(context);
      }
      if (mounted) setState(() => busy = false);
    } catch (x) {
      if (!mounted) return;
      setState(() { busy = false; error = authErrorKey(x); });
      if (x is ApiException && x.status == 403) {   // correct password, unverified mailbox: offer the verification screen
        Navigator.of(context).push(MaterialPageRoute(builder: (_) => CheckEmailScreen(email: e, password: pass.text)));
      }
    }
  }

  @override
  Widget build(BuildContext c) => Scaffold(appBar: AppBar(), body: NexoraBackground(child: SafeArea(child: ListView(padding: const EdgeInsets.all(24), children: [
        SegmentedButton<bool>(segments: [ButtonSegment(value: false, label: Text(c.tr('sign_in'))), ButtonSegment(value: true, label: Text(c.tr('create_account')))], selected: {register},
            onSelectionChanged: (s) => setState(() { register = s.first; error = null; })),
        const SizedBox(height: 20),
        if (register) ...[TextField(controller: name, maxLength: 80, textInputAction: TextInputAction.next, decoration: InputDecoration(labelText: c.tr('display_name_optional'))), const SizedBox(height: 4)],
        TextField(controller: email, keyboardType: TextInputType.emailAddress, textDirection: TextDirection.ltr, autocorrect: false, autofillHints: const [AutofillHints.email], textInputAction: TextInputAction.next,
            decoration: InputDecoration(labelText: c.tr('email'))),
        const SizedBox(height: 12),
        TextField(controller: pass, obscureText: true, textDirection: TextDirection.ltr, autofillHints: [register ? AutofillHints.newPassword : AutofillHints.password], onSubmitted: (_) => _submit(),
            decoration: InputDecoration(labelText: c.tr('password'), helperText: register ? c.tr('password_hint') : null, helperMaxLines: 2)),
        if (error != null) Padding(padding: const EdgeInsets.only(top: 12), child: Text(c.tr(error!), style: const TextStyle(color: danger))),
        const SizedBox(height: 20),
        PrimaryButton(label: c.tr(register ? 'create_account' : 'sign_in'), icon: register ? Icons.person_add : Icons.login, busy: busy, onPressed: _submit),
        if (!register) TextButton(onPressed: () => Navigator.of(c).push(MaterialPageRoute(builder: (_) => ForgotPasswordScreen(initialEmail: email.text.trim()))), child: Text(c.tr('forgot_password'))),
        const SizedBox(height: 12), Text(c.tr('email_note_net'), style: const TextStyle(fontSize: 12, color: Colors.white60)),
      ]))));
}

class CheckEmailScreen extends StatefulWidget {
  final String email, password; final bool fromRegistration;
  const CheckEmailScreen({super.key, required this.email, required this.password, this.fromRegistration = false});
  @override State<CheckEmailScreen> createState() => _C();
}
class _C extends State<CheckEmailScreen> {
  int wait = 60; Timer? _t; bool busy = false, tokenMode = false; String? msg;
  final token = TextEditingController();
  @override void initState() { super.initState(); _t = Timer.periodic(const Duration(seconds: 1), (_) { if (wait > 0 && mounted) setState(() => wait--); }); }
  @override void dispose() { _t?.cancel(); token.dispose(); super.dispose(); }

  Future<void> _resend() async {
    if (await guarded(context, () async { await Api.emailResend(widget.email, _lang(context)); return true; }) == true && mounted) setState(() { wait = 60; msg = null; });
  }
  Future<void> _signIn() async {
    setState(() { busy = true; msg = null; });
    try { await Api.emailLogin(widget.email, widget.password); if (mounted) await AppState.I.afterSignIn(context, isNew: widget.fromRegistration); }
    catch (x) { if (mounted) setState(() => msg = authErrorKey(x)); }
    if (mounted) setState(() => busy = false);
  }
  Future<void> _verify() async {
    try { await Api.emailVerify(token.text.trim()); if (mounted) { setState(() => msg = 'email_verified_ok'); await _signIn(); } }
    catch (x) { if (mounted) setState(() => msg = x is ApiException && x.status == 400 ? 'token_invalid' : authErrorKey(x)); }
  }

  @override
  Widget build(BuildContext c) => Scaffold(appBar: AppBar(), body: NexoraBackground(child: SafeArea(child: ListView(padding: const EdgeInsets.all(24), children: [
        const SizedBox(height: 16), const Icon(Icons.mark_email_unread_outlined, size: 64, color: cyan), const SizedBox(height: 16),
        Text(c.tr('check_email_title'), style: Theme.of(c).textTheme.headlineSmall, textAlign: TextAlign.center), const SizedBox(height: 12),
        Text(c.tr('check_email_body', {'email': widget.email}), textAlign: TextAlign.center, style: const TextStyle(color: Colors.white70)),
        if (msg != null) Padding(padding: const EdgeInsets.only(top: 12), child: Text(c.tr(msg!), textAlign: TextAlign.center, style: TextStyle(color: msg == 'email_verified_ok' ? success : danger))),
        const SizedBox(height: 20),
        PrimaryButton(label: c.tr('i_confirmed'), icon: Icons.login, busy: busy, onPressed: _signIn),
        const SizedBox(height: 8),
        OutlinedButton(onPressed: wait > 0 ? null : _resend, child: Text(wait > 0 ? c.tr('resend_wait', {'s': '$wait'}) : c.tr('resend'))),
        TextButton(onPressed: () => setState(() => tokenMode = !tokenMode), child: Text(c.tr('have_token'))),
        if (tokenMode) ...[
          TextField(controller: token, textDirection: TextDirection.ltr, autocorrect: false, decoration: InputDecoration(labelText: c.tr('token_label'), helperText: c.tr('token_hint'), helperMaxLines: 2)),
          const SizedBox(height: 8), OutlinedButton(onPressed: _verify, child: Text(c.tr('verify')))],
      ]))));
}

class ForgotPasswordScreen extends StatefulWidget { final String initialEmail; const ForgotPasswordScreen({super.key, this.initialEmail = ''}); @override State<ForgotPasswordScreen> createState() => _F(); }
class _F extends State<ForgotPasswordScreen> {
  late final email = TextEditingController(text: widget.initialEmail); bool busy = false, sent = false; String? error;
  Future<void> _send() async {
    if (!_emailRe.hasMatch(email.text.trim())) { setState(() => error = 'email_invalid'); return; }
    setState(() { busy = true; error = null; });
    try { await Api.forgotPassword(email.text.trim(), _lang(context)); if (mounted) setState(() => sent = true); } catch (x) { if (mounted) setState(() => error = authErrorKey(x)); }
    if (mounted) setState(() => busy = false);
  }
  @override void dispose() { email.dispose(); super.dispose(); }
  @override
  Widget build(BuildContext c) => Scaffold(appBar: AppBar(title: Text(c.tr('forgot_title'))), body: NexoraBackground(child: SafeArea(child: ListView(padding: const EdgeInsets.all(24), children: [
        TextField(controller: email, keyboardType: TextInputType.emailAddress, textDirection: TextDirection.ltr, autocorrect: false, decoration: InputDecoration(labelText: c.tr('email'))),
        if (error != null) Padding(padding: const EdgeInsets.only(top: 12), child: Text(c.tr(error!), style: const TextStyle(color: danger))),
        if (sent) Padding(padding: const EdgeInsets.only(top: 12), child: Text(c.tr('forgot_sent'), style: const TextStyle(color: success))),
        const SizedBox(height: 16), PrimaryButton(label: c.tr('send_link'), icon: Icons.send, busy: busy, onPressed: _send),
        TextButton(onPressed: () => Navigator.of(c).push(MaterialPageRoute(builder: (_) => const ResetPasswordScreen())), child: Text(c.tr('have_token'))),
      ]))));
}

class ResetPasswordScreen extends StatefulWidget { const ResetPasswordScreen({super.key}); @override State<ResetPasswordScreen> createState() => _R(); }
class _R extends State<ResetPasswordScreen> {
  final token = TextEditingController(), pass = TextEditingController(); bool busy = false; String? error, done;
  @override void dispose() { token.dispose(); pass.dispose(); super.dispose(); }
  Future<void> _go() async {
    setState(() { busy = true; error = null; });
    try { await Api.resetPassword(token.text.trim(), pass.text); if (mounted) setState(() => done = 'reset_done'); }
    catch (x) { if (mounted) setState(() => error = x is ApiException && x.status == 400 ? 'token_invalid' : authErrorKey(x)); }
    if (mounted) setState(() => busy = false);
  }
  @override
  Widget build(BuildContext c) => Scaffold(appBar: AppBar(title: Text(c.tr('reset_title'))), body: NexoraBackground(child: SafeArea(child: ListView(padding: const EdgeInsets.all(24), children: [
        TextField(controller: token, textDirection: TextDirection.ltr, autocorrect: false, decoration: InputDecoration(labelText: c.tr('token_label'), helperText: c.tr('token_hint'), helperMaxLines: 2)), const SizedBox(height: 12),
        TextField(controller: pass, obscureText: true, textDirection: TextDirection.ltr, decoration: InputDecoration(labelText: c.tr('new_password'), helperText: c.tr('password_hint'), helperMaxLines: 2)),
        if (error != null) Padding(padding: const EdgeInsets.only(top: 12), child: Text(c.tr(error!), style: const TextStyle(color: danger))),
        if (done != null) Padding(padding: const EdgeInsets.only(top: 12), child: Text(c.tr(done!), style: const TextStyle(color: success))),
        const SizedBox(height: 16), PrimaryButton(label: c.tr('save_password'), icon: Icons.lock_reset, busy: busy, onPressed: _go),
      ]))));
}
