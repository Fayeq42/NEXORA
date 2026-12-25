import 'package:flutter/material.dart';
import '../core/strings.dart';
import '../core/theme.dart';
import '../core/widgets.dart';
import '../services/app_state.dart';
import 'login.dart';

class WelcomeScreen extends StatelessWidget {
  const WelcomeScreen({super.key});
  @override
  Widget build(BuildContext c) => Scaffold(body: NexoraBackground(child: SafeArea(child: Padding(padding: const EdgeInsets.all(28),
      child: Column(children: [
        const Spacer(flex: 2), const NexoraLogo(size: 130), const SizedBox(height: 24),
        const Text('NEXORA', style: TextStyle(fontSize: 34, fontWeight: FontWeight.w800, letterSpacing: 6, color: cyan)),
        const SizedBox(height: 16),
        Text(c.tr('tagline'), style: Theme.of(c).textTheme.titleLarge, textAlign: TextAlign.center),
        const SizedBox(height: 8),
        Text(c.tr('welcome_sub'), textAlign: TextAlign.center, style: const TextStyle(color: Colors.white70)),
        const Spacer(flex: 3),
        PrimaryButton(label: c.tr('get_started'), onPressed: () => Navigator.of(c).push(MaterialPageRoute(builder: (_) => const LoginScreen()))),
        const SizedBox(height: 12),
        _LangRow(),
      ])))));
}

class _LangRow extends StatelessWidget {
  @override
  Widget build(BuildContext c) => Wrap(alignment: WrapAlignment.center, spacing: 8, children: [
        for (final e in localeNames.entries) TextButton(onPressed: () => AppState.I.setLocale(e.key), child: Text(e.value))]);
}
