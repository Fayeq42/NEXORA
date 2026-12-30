import 'package:flutter/material.dart';
import '../core/strings.dart';
import '../core/theme.dart';
import '../core/widgets.dart';
import '../services/api.dart';
import '../services/call_controller.dart';

class UserDetailsScreen extends StatefulWidget { final String username; const UserDetailsScreen({super.key, required this.username}); @override State<UserDetailsScreen> createState() => _D(); }
class _D extends State<UserDetailsScreen> {
  late Future<Map> f = Api.userDetails(widget.username);
  void _reload() => setState(() => f = Api.userDetails(widget.username));

  Future<void> _toggle(Map u, {required bool block}) async {
    final on = block ? u['is_blocked'] == true : u['is_contact'] == true;
    final ok = await guarded(context, () async {
      if (block) { on ? await Api.unblock(u['username']) : await Api.block(u['username']); }
      else { on ? await Api.removeContact(u['username']) : await Api.addContact(u['username']); }
      return true;
    });
    if (ok == true) _reload();
  }

  @override
  Widget build(BuildContext c) => Scaffold(appBar: AppBar(title: Text(c.tr('user_details'))), body: NexoraBackground(child: FutureBuilder<Map>(future: f, builder: (_, s) {
        if (s.connectionState != ConnectionState.done) return const Center(child: CircularProgressIndicator());
        if (s.hasError) return ErrorRetry(message: errorText(c, s.error!), onRetry: _reload);
        final u = s.data!; final name = (u['display_name'] ?? '').toString();
        final blocked = u['is_blocked'] == true;
        final presence = u['online'] == true ? c.tr('online') : (u['last_seen'] != null ? c.tr('last_seen', {'t': fmtTime(u['last_seen'])}) : '');
        return ListView(padding: const EdgeInsets.all(24), children: [
          Center(child: Avatar(url: u['avatar_url'], name: name.isEmpty ? '${u['username']}' : name, radius: 54)), const SizedBox(height: 16),
          Text(name.isEmpty ? '@${u['username']}' : name, textAlign: TextAlign.center, style: Theme.of(c).textTheme.headlineSmall),
          Text('@${u['username']}', textAlign: TextAlign.center, textDirection: TextDirection.ltr, style: const TextStyle(color: cyan)),
          if ((u['status'] ?? '').toString().isNotEmpty) Padding(padding: const EdgeInsets.only(top: 8), child: Text('${u['status']}', textAlign: TextAlign.center, style: const TextStyle(color: Colors.white70))),
          if (presence.isNotEmpty) Padding(padding: const EdgeInsets.only(top: 6), child: Text(presence, textAlign: TextAlign.center, style: TextStyle(color: u['online'] == true ? success : Colors.white54))),
          const SizedBox(height: 24),
          if (blocked) Padding(padding: const EdgeInsets.only(bottom: 12), child: Text(c.tr('user_blocked_note'), textAlign: TextAlign.center, style: const TextStyle(color: danger))),
          PrimaryButton(label: c.tr('voice_call'), icon: Icons.call, onPressed: blocked ? null : () => CallController.I.dial(u['username'], name, u['avatar_url'], withVideo: false)),
          const SizedBox(height: 10),
          PrimaryButton(label: c.tr('video_call'), icon: Icons.videocam, onPressed: blocked ? null : () => CallController.I.dial(u['username'], name, u['avatar_url'], withVideo: true)),
          const SizedBox(height: 10),
          OutlinedButton.icon(onPressed: () => _toggle(u, block: false), icon: Icon(u['is_contact'] == true ? Icons.person_remove : Icons.person_add),
              label: Text(c.tr(u['is_contact'] == true ? 'remove_contact' : 'add_contact'))),
          const SizedBox(height: 10),
          OutlinedButton.icon(style: OutlinedButton.styleFrom(foregroundColor: danger), onPressed: () => _toggle(u, block: true),
              icon: Icon(blocked ? Icons.lock_open : Icons.block), label: Text(c.tr(blocked ? 'unblock' : 'block_user'))),
        ]);
      })));
}
