import 'package:flutter/material.dart';
import 'package:image_picker/image_picker.dart';
import '../core/strings.dart';
import '../core/theme.dart';
import '../core/widgets.dart';
import '../services/api.dart';
import '../services/app_state.dart';

class ProfileScreen extends StatefulWidget { const ProfileScreen({super.key}); @override State<ProfileScreen> createState() => _P(); }
class _P extends State<ProfileScreen> {
  late final name = TextEditingController(text: '${AppState.I.me?['display_name'] ?? ''}');
  late final status = TextEditingController(text: '${AppState.I.me?['status'] ?? ''}');
  late final user = TextEditingController(text: '${AppState.I.me?['username'] ?? ''}');
  bool busy = false; String? userError;
  static final _re = RegExp(r'^[a-z0-9_]{3,32}$');

  Future<void> _photo() async {
    final x = await ImagePicker().pickImage(source: ImageSource.gallery, maxWidth: 768, maxHeight: 768, imageQuality: 85);
    if (x == null || !mounted) return;
    final r = await guarded(context, () => Api.uploadAvatar(x.path));
    if (r != null) { await AppState.I.refreshMe(); if (mounted) setState(() {}); }
  }

  Future<void> _save() async {
    final u = user.text.trim().toLowerCase().replaceFirst('@', '');
    if (!_re.hasMatch(u)) { setState(() => userError = context.tr('username_invalid')); return; }
    setState(() { busy = true; userError = null; });
    try {
      await Api.updateMe(username: u, displayName: name.text.trim(), status: status.text.trim());
      await AppState.I.refreshMe();
      if (mounted) { snack(context, context.tr('saved')); setState(() => busy = false); }
    } on ApiException catch (e) {
      if (mounted) setState(() { busy = false; if (e.status == 409) { userError = context.tr('username_taken'); } else { snack(context, errorText(context, e)); } });
    }
  }

  @override
  Widget build(BuildContext c) {
    final me = AppState.I.me ?? {};
    return Scaffold(appBar: AppBar(title: Text(c.tr('profile'))), body: NexoraBackground(child: ListView(padding: const EdgeInsets.all(24), children: [
      Center(child: Stack(children: [Avatar(url: me['avatar_url'], name: name.text, radius: 56),
        PositionedDirectional(end: 0, bottom: 0, child: CircleAvatar(radius: 18, backgroundColor: blue, child: IconButton(padding: EdgeInsets.zero, tooltip: c.tr('change_photo'), icon: const Icon(Icons.camera_alt, size: 18), onPressed: _photo)))])),
      const SizedBox(height: 24),
      TextField(controller: name, maxLength: 80, decoration: InputDecoration(labelText: c.tr('display_name'))), const SizedBox(height: 8),
      TextField(controller: user, textDirection: TextDirection.ltr, autocorrect: false, decoration: InputDecoration(labelText: c.tr('username'), prefixText: '@', errorText: userError)), const SizedBox(height: 16),
      TextField(controller: status, maxLength: 140, decoration: InputDecoration(labelText: c.tr('status_label'))), const SizedBox(height: 16),
      PrimaryButton(label: c.tr('save'), icon: Icons.check, busy: busy, onPressed: _save),
    ])));
  }
}
