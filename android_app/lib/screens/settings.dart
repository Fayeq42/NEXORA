import 'package:flutter/material.dart';
import '../core/strings.dart';
import '../core/theme.dart';
import '../core/widgets.dart';
import '../services/api.dart';
import '../services/app_state.dart';
import '../services/network_settings.dart';
import '../services/native.dart';
import '../services/push_service.dart';
import 'about.dart';
import 'auth_methods.dart';
import 'diagnostics.dart';
import 'privacy.dart';
import 'profile.dart';

class SettingsView extends StatelessWidget {
  const SettingsView({super.key});
  void _push(BuildContext c, Widget w) => Navigator.of(c).push(MaterialPageRoute(builder: (_) => w));

  Future<bool> _confirm(BuildContext c, String msg) async => await showDialog<bool>(context: c, builder: (d) => AlertDialog(content: Text(msg), actions: [
        TextButton(onPressed: () => Navigator.pop(d, false), child: Text(c.tr('cancel'))),
        TextButton(onPressed: () => Navigator.pop(d, true), child: Text(c.tr('confirm')))])) ?? false;

  Future<void> _pushTest(BuildContext c) async {
    snack(c, c.tr('push_test_running'));
    try {
      final before = await Native.lastPushTestAt(); final r = await Api.testPush();
      if (r['configured'] != true) { if (c.mounted) snack(c, c.tr('push_test_unconfigured')); return; }
      var got = false;
      for (var i = 0; i < 10 && !got; i++) { await Future.delayed(const Duration(seconds: 1)); got = (await Native.lastPushTestAt()) > before; }
      if (c.mounted) snack(c, c.tr(got ? 'push_test_ok' : 'push_test_fail'));
    } catch (e) { if (c.mounted) snack(c, errorText(c, e)); }
  }

  static String _pushKey(String p) => const {'auto': 'push_auto', 'fcm': 'push_fcm', 'hms': 'push_hms', 'unifiedpush': 'push_up'}[p] ?? 'push_auto';

  void _providerDialog(BuildContext c) => showDialog(context: c, builder: (d) => SimpleDialog(title: Text(c.tr('push_provider')), children: [
        for (final p in const ['auto', 'fcm', 'hms', 'unifiedpush']) RadioListTile<String>(value: p, groupValue: PushService.preference, title: Text(c.tr(_pushKey(p))),
            onChanged: (v) { PushService.setPreference(v!); Navigator.pop(d); })]));

  void _language(BuildContext c) => showDialog(context: c, builder: (d) => SimpleDialog(title: Text(c.tr('language')), children: [
        for (final e in localeNames.entries) RadioListTile<String>(value: e.key, groupValue: AppState.I.locale.languageCode, title: Text(e.value),
            onChanged: (v) { AppState.I.setLocale(v!); Navigator.pop(d); })]));

  @override
  Widget build(BuildContext c) => ListView(children: [
        ListTile(leading: const Icon(Icons.person), title: Text(c.tr('profile')), onTap: () => _push(c, const ProfileScreen())),
        ListTile(leading: const Icon(Icons.language), title: Text(c.tr('language')), subtitle: Text(localeNames[AppState.I.locale.languageCode] ?? ''), onTap: () => _language(c)),
        ListTile(leading: const Icon(Icons.key), title: Text(c.tr('methods_title')), onTap: () => _push(c, const AuthMethodsScreen())),
        ListTile(leading: const Icon(Icons.lock_outline), title: Text(c.tr('privacy')), onTap: () => _push(c, const PrivacyScreen())),
        ListTile(leading: const Icon(Icons.network_check), title: Text(c.tr('diagnostics')), onTap: () => _push(c, const DiagnosticsScreen())),
        FutureBuilder<bool>(future: Native.canUseFullScreenIntent(), builder: (_, s) => s.data == false
            ? ListTile(leading: const Icon(Icons.screen_lock_portrait, color: Colors.amber), title: Text(c.tr('fs_allow')), subtitle: Text(c.tr('call_alerts')), onTap: Native.openFullScreenIntentSettings)
            : ListTile(leading: const Icon(Icons.screen_lock_portrait), title: Text(c.tr('call_alerts')), subtitle: Text(c.tr('fs_ok')))),
        if (!PushService.ready) ListTile(leading: const Icon(Icons.notifications_off, color: Colors.amber), title: Text(c.tr('push_off'))),
        StatefulBuilder(builder: (ctx, set) => SwitchListTile(secondary: const Icon(Icons.alt_route), title: Text(c.tr('conn_relay')), subtitle: Text(c.tr('conn_relay_sub')),
            value: NetworkSettings.relayOnly, onChanged: (v) async { await NetworkSettings.setRelayOnly(v); set(() {}); })),
        FutureBuilder<Map>(future: Native.powerInfo(), builder: (_, s) => ListTile(
            leading: Icon(Icons.battery_saver, color: s.data?['ignoringBatteryOptimizations'] == false ? Colors.amber : null), title: Text(c.tr('battery_opt')),
            subtitle: Text(s.data?['ignoringBatteryOptimizations'] == true ? c.tr('battery_ok') : c.tr('battery_sub')),
            onTap: () => showDialog(context: c, builder: (d) => AlertDialog(content: Text(c.tr('oem_help')), actions: [
              TextButton(onPressed: () => Navigator.pop(d), child: Text(c.tr('cancel'))),
              TextButton(onPressed: () { Native.openBatterySettings(); Navigator.pop(d); }, child: Text(c.tr('open_settings')))])))),
        ListTile(leading: const Icon(Icons.hub_outlined), title: Text(c.tr('push_provider')),
            subtitle: Text(PushService.status.isEmpty ? c.tr(_pushKey(PushService.preference)) : '${c.tr(_pushKey(PushService.preference))} · ${PushService.status.entries.map((e) => '${e.key}: ${e.value}').join(', ')}'),
            onTap: () => _providerDialog(c)),
        ListTile(leading: const Icon(Icons.notifications_active_outlined), title: Text(c.tr('push_test')), subtitle: Text(c.tr('push_test_sub')), onTap: () => _pushTest(c)),
        ListTile(leading: const Icon(Icons.info_outline), title: Text(c.tr('about')), onTap: () => _push(c, const AboutScreen())),
        const Divider(),
        ListTile(leading: const Icon(Icons.logout), title: Text(c.tr('logout')), onTap: () async { if (await _confirm(c, c.tr('logout'))) AppState.I.signOut(); }),
        ListTile(leading: const Icon(Icons.delete_forever, color: danger), title: Text(c.tr('delete_account'), style: const TextStyle(color: danger)),
            onTap: () async { if (await _confirm(c, c.tr('delete_confirm'))) { await guarded(c, AppState.I.deleteAccountAndSignOut); } }),
      ]);
}
