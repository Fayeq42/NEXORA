import 'package:flutter/material.dart';
import '../core/strings.dart';
import '../core/theme.dart';
import '../core/widgets.dart';
import '../services/app_state.dart';
import '../services/call_controller.dart';
import 'contacts.dart';
import 'history.dart';
import 'profile.dart';
import 'search.dart';
import 'settings.dart';

class Dashboard extends StatefulWidget { const Dashboard({super.key}); @override State<Dashboard> createState() => _D(); }
class _D extends State<Dashboard> {
  int tab = 0;
  @override
  Widget build(BuildContext c) {
    final titles = [c.tr('home'), c.tr('contacts'), c.tr('search'), c.tr('settings')];
    return Scaffold(
      appBar: AppBar(title: Row(mainAxisSize: MainAxisSize.min, children: [const NexoraLogo(size: 28), const SizedBox(width: 8), Text(titles[tab])])),
      body: NexoraBackground(child: Column(children: [
        ListenableBuilder(listenable: CallController.I, builder: (_, __) => CallController.I.signalingUp ? const SizedBox.shrink()
            : Container(width: double.infinity, color: danger.withOpacity(.85), padding: const EdgeInsets.all(6),
                child: Text(c.tr('reconnect_banner'), textAlign: TextAlign.center, style: const TextStyle(fontSize: 12)))),
        Expanded(child: IndexedStack(index: tab, children: const [HomeView(), ContactsView(), SearchView(), SettingsView()])),
      ])),
      bottomNavigationBar: NavigationBar(selectedIndex: tab, onDestinationSelected: (i) => setState(() => tab = i), destinations: [
        NavigationDestination(icon: const Icon(Icons.home_outlined), selectedIcon: const Icon(Icons.home), label: titles[0]),
        NavigationDestination(icon: const Icon(Icons.people_outline), selectedIcon: const Icon(Icons.people), label: titles[1]),
        NavigationDestination(icon: const Icon(Icons.search), label: titles[2]),
        NavigationDestination(icon: const Icon(Icons.settings_outlined), selectedIcon: const Icon(Icons.settings), label: titles[3]),
      ]),
    );
  }
}

class HomeView extends StatelessWidget {
  const HomeView({super.key});
  @override
  Widget build(BuildContext c) => ListenableBuilder(listenable: AppState.I, builder: (_, __) {
        final me = AppState.I.me ?? {};
        final name = (me['display_name'] ?? '').toString();
        return ListView(padding: const EdgeInsets.all(16), children: [
          Card(color: navy2, child: ListTile(
            onTap: () => Navigator.of(c).push(MaterialPageRoute(builder: (_) => const ProfileScreen())),
            leading: Avatar(url: me['avatar_url'], name: name.isEmpty ? '${me['username'] ?? ''}' : name, radius: 26),
            title: Text(name.isEmpty ? '@${me['username'] ?? ''}' : name), subtitle: Text('@${me['username'] ?? ''}', textDirection: TextDirection.ltr, style: const TextStyle(color: cyan)),
            trailing: const Icon(Icons.chevron_right))),
          const SizedBox(height: 12),
          Row(children: [Expanded(child: Text(c.tr('recents'), style: Theme.of(c).textTheme.titleMedium)),
            TextButton(onPressed: () => Navigator.of(c).push(MaterialPageRoute(builder: (_) => const CallHistoryScreen())), child: Text(c.tr('see_all')))]),
          const HistoryList(limit: 6),
        ]);
      });
}
