import 'package:flutter/material.dart';
import '../core/strings.dart';
import '../core/theme.dart';
import '../core/widgets.dart';

const appVersion = '0.5.0';

class AboutScreen extends StatelessWidget {
  const AboutScreen({super.key});
  @override
  Widget build(BuildContext c) => Scaffold(appBar: AppBar(title: Text(c.tr('about'))), body: NexoraBackground(child: Padding(padding: const EdgeInsets.all(28), child: Column(children: [
        const SizedBox(height: 24), const NexoraLogo(size: 110), const SizedBox(height: 16),
        const Text('NEXORA', style: TextStyle(fontSize: 28, fontWeight: FontWeight.w800, letterSpacing: 6, color: cyan)),
        Text('${c.tr('version')} $appVersion', style: const TextStyle(color: Colors.white60)), const SizedBox(height: 24),
        Text(c.tr('about_text'), textAlign: TextAlign.center), const SizedBox(height: 16),
        Text(c.tr('e2ee_note'), textAlign: TextAlign.center, style: const TextStyle(color: Colors.white60, fontSize: 12)),
      ]))));
}
