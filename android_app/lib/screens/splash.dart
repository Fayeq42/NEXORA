import 'package:flutter/material.dart';
import '../core/theme.dart';
import '../core/widgets.dart';
import '../services/app_state.dart';
import 'dashboard.dart';
import 'welcome.dart';

class SplashScreen extends StatefulWidget { const SplashScreen({super.key}); @override State<SplashScreen> createState() => _S(); }

class _S extends State<SplashScreen> with SingleTickerProviderStateMixin {
  late final AnimationController _a = AnimationController(vsync: this, duration: const Duration(milliseconds: 900))..forward();

  @override
  void initState() { super.initState(); _boot(); }
  @override
  void dispose() { _a.dispose(); super.dispose(); }

  Future<void> _boot() async {
    final results = await Future.wait([Future.delayed(const Duration(milliseconds: 1100)), AppState.I.loadMe()]);
    final signedIn = results[1] as bool;
    if (signedIn) await AppState.I.startSession();
    if (!mounted) return;
    Navigator.of(context).pushReplacement(MaterialPageRoute(builder: (_) => signedIn ? const Dashboard() : const WelcomeScreen()));
  }

  @override
  Widget build(BuildContext c) => Scaffold(body: NexoraBackground(child: Center(child: FadeTransition(opacity: _a,
      child: ScaleTransition(scale: Tween(begin: .85, end: 1.0).animate(CurvedAnimation(parent: _a, curve: Curves.easeOutBack)),
          child: Column(mainAxisSize: MainAxisSize.min, children: const [
            NexoraLogo(size: 120), SizedBox(height: 16),
            Text('NEXORA', style: TextStyle(fontSize: 30, fontWeight: FontWeight.w700, letterSpacing: 6, color: cyan))]))))));
}
