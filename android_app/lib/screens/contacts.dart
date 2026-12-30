import 'package:flutter/material.dart';
import '../core/strings.dart';
import '../core/widgets.dart';
import '../services/api.dart';
import '../services/call_controller.dart';
import 'user_details.dart';

class ContactsView extends StatefulWidget { const ContactsView({super.key}); @override State<ContactsView> createState() => _C(); }
class _C extends State<ContactsView> {
  late Future<List> f = Api.contacts();
  void _reload() => setState(() => f = Api.contacts());
  @override
  Widget build(BuildContext c) => FutureBuilder<List>(future: f, builder: (_, s) {
        if (s.connectionState != ConnectionState.done) return const Center(child: CircularProgressIndicator());
        if (s.hasError) return ErrorRetry(message: errorText(c, s.error!), onRetry: _reload);
        if (s.data!.isEmpty) return Center(child: Padding(padding: const EdgeInsets.all(32), child: Text(c.tr('no_contacts'), textAlign: TextAlign.center, style: const TextStyle(color: Colors.white60))));
        return RefreshIndicator(onRefresh: () async => _reload(), child: ListView(children: [for (final u in s.data!) UserTile(user: u,
            onTap: () async { await Navigator.of(c).push(MaterialPageRoute(builder: (_) => UserDetailsScreen(username: u['username']))); _reload(); },
            trailing: Row(mainAxisSize: MainAxisSize.min, children: [
              IconButton(icon: const Icon(Icons.call), tooltip: c.tr('voice_call'), onPressed: () => CallController.I.dial(u['username'], '${u['display_name'] ?? ''}', u['avatar_url'], withVideo: false)),
              IconButton(icon: const Icon(Icons.videocam), tooltip: c.tr('video_call'), onPressed: () => CallController.I.dial(u['username'], '${u['display_name'] ?? ''}', u['avatar_url'], withVideo: true))]))]));
      });
}
