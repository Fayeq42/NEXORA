import 'package:flutter/material.dart';
import 'package:google_sign_in/google_sign_in.dart';
import '../services/api.dart';
import '../services/call_service.dart';

/// Minimal first-release shell: Google login, username search, start voice/video call.
/// The remaining screens in the spec (splash, profile, settings, diagnostics, i18n/RTL, native
/// incoming-call UI via FCM/ConnectionService) are NOT implemented yet. See docs/STATUS in README.
class HomeScreen extends StatefulWidget { const HomeScreen({super.key}); @override State<HomeScreen> createState() => _S(); }

class _S extends State<HomeScreen> {
  final calls = CallService();
  List results = [];
  bool signedIn = false;

  Future<void> login() async {
    // serverClientId = the WEB OAuth client id from Google Cloud (see docs/google_auth.md)
    final acct = await GoogleSignIn(scopes: ['email'], serverClientId: const String.fromEnvironment('GOOGLE_WEB_CLIENT_ID')).signIn();
    final auth = await acct?.authentication;
    if (auth?.idToken != null && await Api.googleLogin(auth!.idToken!)) {
      await calls.connect();
      setState(() => signedIn = true);
    }
  }

  @override
  Widget build(BuildContext c) => Scaffold(
    appBar: AppBar(title: const Text('NEXORA')),
    body: !signedIn
      ? Center(child: FilledButton.icon(onPressed: login, icon: const Icon(Icons.login), label: const Text('Continue with Google')))
      : Column(children: [
          Padding(padding: const EdgeInsets.all(12), child: TextField(
            decoration: const InputDecoration(hintText: 'Search @username'),
            onChanged: (q) async { final r = await Api.search(q); setState(() => results = r); })),
          Expanded(child: ListView(children: [for (final u in results) ListTile(
            title: Text(u['display_name'] ?? ''), subtitle: Text('@${u['username']}'),
            trailing: Row(mainAxisSize: MainAxisSize.min, children: [
              IconButton(icon: const Icon(Icons.call), onPressed: () => calls.call(u['username'], video: false)),
              IconButton(icon: const Icon(Icons.videocam), onPressed: () => calls.call(u['username'], video: true)),
            ]))])),
        ]),
  );
}
