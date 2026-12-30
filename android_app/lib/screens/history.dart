import 'package:flutter/material.dart';
import '../core/strings.dart';
import '../core/theme.dart';
import '../core/widgets.dart';
import '../services/api.dart';
import '../services/call_controller.dart';
import 'user_details.dart';

class CallHistoryScreen extends StatelessWidget {
  const CallHistoryScreen({super.key});
  @override
  Widget build(BuildContext c) => Scaffold(appBar: AppBar(title: Text(c.tr('call_history'))), body: const NexoraBackground(child: HistoryList()));
}

/// Real call records from the server. Reloads whenever a call ends.
class HistoryList extends StatefulWidget {
  final int? limit; const HistoryList({super.key, this.limit});
  @override State<HistoryList> createState() => _H();
}
class _H extends State<HistoryList> {
  late Future<List> f = Api.history();
  void _reload() => setState(() => f = Api.history());
  @override void initState() { super.initState(); CallController.I.historyTick.addListener(_reload); }
  @override void dispose() { CallController.I.historyTick.removeListener(_reload); super.dispose(); }

  String _label(BuildContext c, Map h) {
    if (h['kind'] == 'test') return c.tr('test_kind');
    final o = h['outcome'];
    if (o == 'missed') return c.tr('missed');
    if (o == 'rejected') return c.tr('rejected');
    if (o == 'busy') return c.tr('busy_c');
    return c.tr(h['incoming'] == true ? 'incoming' : 'outgoing');
  }

  @override
  Widget build(BuildContext c) => FutureBuilder<List>(future: f, builder: (_, s) {
        if (s.connectionState != ConnectionState.done) return const Center(child: CircularProgressIndicator());
        if (s.hasError) return ErrorRetry(message: errorText(c, s.error!), onRetry: _reload);
        var items = s.data!;
        if (widget.limit != null && items.length > widget.limit!) items = items.sublist(0, widget.limit!);
        if (items.isEmpty) return Center(child: Text(c.tr('no_calls'), style: const TextStyle(color: Colors.white60)));
        return RefreshIndicator(onRefresh: () async => _reload(), child: ListView.builder(
            shrinkWrap: widget.limit != null, physics: widget.limit != null ? const NeverScrollableScrollPhysics() : null, itemCount: items.length,
            itemBuilder: (_, i) {
              final h = items[i] as Map; final p = h['peer'] as Map?;
              final bad = h['outcome'] == 'missed' && h['incoming'] == true;
              final icon = h['incoming'] == true ? (bad ? Icons.call_missed : Icons.call_received) : Icons.call_made;
              final name = p == null ? '—' : ((p['display_name'] ?? '').toString().isEmpty ? '@${p['username']}' : p['display_name']);
              final dur = h['duration'] == null ? '' : ' · ${(h['duration'] ~/ 60)}:${(h['duration'] % 60).toString().padLeft(2, '0')}';
              return ListTile(
                leading: Avatar(url: p?['avatar_url'], name: '$name'),
                title: Text('$name', style: TextStyle(color: bad ? danger : null)),
                subtitle: Row(children: [Icon(icon, size: 14, color: bad ? danger : Colors.white60), const SizedBox(width: 4),
                  Flexible(child: Text('${_label(c, h)}$dur · ${fmtTime(h['started_at'])}', overflow: TextOverflow.ellipsis))]),
                trailing: (p == null || h['kind'] == 'test') ? null : IconButton(tooltip: c.tr('call_back'), icon: Icon(h['kind'] == 'video' ? Icons.videocam : Icons.call, color: cyan),
                    onPressed: () => CallController.I.dial(p['username'], '${p['display_name'] ?? ''}', p['avatar_url'], withVideo: h['kind'] == 'video')),
                onTap: p == null ? null : () => Navigator.of(c).push(MaterialPageRoute(builder: (_) => UserDetailsScreen(username: p['username']))));
            }));
      });
}
