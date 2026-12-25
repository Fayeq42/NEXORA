import 'package:flutter/material.dart';
import '../core/strings.dart';
import '../core/widgets.dart';
import '../services/api.dart';

class PrivacyScreen extends StatefulWidget { const PrivacyScreen({super.key}); @override State<PrivacyScreen> createState() => _P(); }
class _P extends State<PrivacyScreen> {
  Map? p; List? blocked; Object? error;

  @override void initState() { super.initState(); _load(); }
  Future<void> _load() async {
    try { final r = await Future.wait([Api.privacy(), Api.blocks()]); if (mounted) setState(() { p = r[0] as Map; blocked = r[1] as List; error = null; }); }
    catch (e) { if (mounted) setState(() => error = e); }
  }
  Future<void> _set(Map patch) async {
    final r = await guarded(context, () => Api.setPrivacy(patch));
    if (r != null && mounted) setState(() => p = r);
  }

  @override
  Widget build(BuildContext c) => Scaffold(appBar: AppBar(title: Text(c.tr('privacy'))), body: NexoraBackground(child: error != null
      ? ErrorRetry(message: errorText(c, error!), onRetry: _load)
      : p == null ? const Center(child: CircularProgressIndicator()) : ListView(children: [
          SwitchListTile(title: Text(c.tr('searchable')), subtitle: Text(c.tr('searchable_sub')), value: p!['searchable'] == true, onChanged: (v) => _set({'searchable': v})),
          SwitchListTile(title: Text(c.tr('show_last_seen')), value: p!['show_last_seen'] == true, onChanged: (v) => _set({'show_last_seen': v})),
          Padding(padding: const EdgeInsets.fromLTRB(16, 16, 16, 8), child: Text(c.tr('who_can_call'), style: Theme.of(c).textTheme.titleSmall)),
          Padding(padding: const EdgeInsets.symmetric(horizontal: 16), child: SegmentedButton<String>(
              segments: [ButtonSegment(value: 'everyone', label: Text(c.tr('everyone'))), ButtonSegment(value: 'contacts', label: Text(c.tr('contacts_only')))],
              selected: {'${p!['allow_calls_from']}'}, onSelectionChanged: (s) => _set({'allow_calls_from': s.first}))),
          Padding(padding: const EdgeInsets.fromLTRB(16, 24, 16, 8), child: Text(c.tr('blocked_users'), style: Theme.of(c).textTheme.titleSmall)),
          if (blocked!.isEmpty) Padding(padding: const EdgeInsets.all(16), child: Text(c.tr('no_blocked'), style: const TextStyle(color: Colors.white60))),
          for (final u in blocked!) UserTile(user: u, trailing: TextButton(child: Text(c.tr('unblock')), onPressed: () async {
            if (await guarded(c, () => Api.unblock(u['username']).then((_) => true)) == true) _load();
          })),
        ])));
}
