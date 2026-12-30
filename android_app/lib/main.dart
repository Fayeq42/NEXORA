import 'package:flutter/material.dart';
import 'core/strings.dart';
import 'core/theme.dart';
import 'screens/splash.dart';
import 'services/app_state.dart';
import 'services/endpoints.dart';
import 'services/network_settings.dart';
import 'services/push_service.dart';

Future<void> main() async {
  WidgetsFlutterBinding.ensureInitialized();
  await PushService.initFirebase();   // tolerant: app still runs without google-services.json
  await AppState.I.loadLocale();
  await Endpoints.load();
  await NetworkSettings.load();
  runApp(const NexoraApp());
}

class NexoraApp extends StatelessWidget {
  const NexoraApp({super.key});
  @override
  Widget build(BuildContext context) => ListenableBuilder(
      listenable: AppState.I,
      builder: (_, __) => MaterialApp(
          title: 'NEXORA', debugShowCheckedModeBanner: false, theme: nexoraTheme, navigatorKey: navigatorKey,
          locale: AppState.I.locale, supportedLocales: supportedLocales, localizationsDelegates: appDelegates,
          home: const SplashScreen()));
}
