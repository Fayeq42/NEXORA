import 'dart:async';
import 'package:flutter/material.dart';
import '../core/strings.dart';
import '../core/widgets.dart';
import '../services/api.dart';
import '../services/call_controller.dart';
import 'user_details.dart';

class SearchView extends StatefulWidget { const SearchView({super.key}); @override State<SearchView> createState() => _S(); }
class _S extends State<SearchView> {
  List? results; bool loading = false; Object? error; Timer? _deb; String _q = '';

  void _onChanged(String v) {
    _deb?.cancel(); _q = v.trim();
    if (_q.replaceFirst('@', '').length < 2) { setState(() { results = null; error = null; loading = false; }); return; }
    _deb = Timer(const Duration(milliseconds: 350), _run);
  }
  Future<void> _run() async {
    final q = _q; setState(() { loading = true; error = null; });
    try { final r = await Api.search(q); if (mounted && q == _q) setState(() { results = r; loading = false; }); }
    catch (e) { if (mounted) setState(() { error = e; loading = false; }); }
  }
  @override void dispose() { _deb?.cancel(); super.dispose(); }

  @override
  Widget build(BuildContext c) => Column(children: [
        Padding(padding: const EdgeInsets.all(12), child: TextField(onChanged: _onChanged, textDirection: TextDirection.ltr, autocorrect: false,
            decoration: InputDecoration(prefixIcon: const Icon(Icons.search), hintText: c.tr('search_hint')))),
        if (loading) const LinearProgressIndicator(),
        Expanded(child: error != null ? ErrorRetry(message: errorText(c, error!), onRetry: _run)
            : results == null ? Center(child: Padding(padding: const EdgeInsets.all(32), child: Text(c.tr('search_prompt'), textAlign: TextAlign.center, style: const TextStyle(color: Colors.white60))))
            : results!.isEmpty ? Center(child: Text(c.tr('no_results'), style: const TextStyle(color: Colors.white60)))
            : ListView(children: [for (final u in results!) UserTile(user: u,
                onTap: () => Navigator.of(c).push(MaterialPageRoute(builder: (_) => UserDetailsScreen(username: u['username']))),
                trailing: Row(mainAxisSize: MainAxisSize.min, children: [
                  IconButton(icon: const Icon(Icons.call), tooltip: c.tr('voice_call'), onPressed: () => CallController.I.dial(u['username'], '${u['display_name'] ?? ''}', u['avatar_url'], withVideo: false)),
                  IconButton(icon: const Icon(Icons.videocam), tooltip: c.tr('video_call'), onPressed: () => CallController.I.dial(u['username'], '${u['display_name'] ?? ''}', u['avatar_url'], withVideo: true))]))])),
      ]);
}
