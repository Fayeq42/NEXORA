import 'dart:async';
import 'package:flutter/material.dart';
import 'package:permission_handler/permission_handler.dart';
import '../services/api.dart';
import 'strings.dart';
import 'theme.dart';

class NexoraBackground extends StatelessWidget {
  final Widget child;
  const NexoraBackground({super.key, required this.child});
  @override
  Widget build(BuildContext c) => Container(
      decoration: const BoxDecoration(gradient: LinearGradient(begin: Alignment.topCenter, end: Alignment.bottomCenter,
          colors: [Color(0xFF0E1A3F), navy])),
      child: child);
}

/// Original NEXORA mark: orbit ring + "N" + signal dot. Mirrors assets/branding/nexora_logo.svg.
class NexoraLogo extends StatelessWidget {
  final double size;
  const NexoraLogo({super.key, this.size = 96});
  @override
  Widget build(BuildContext c) => CustomPaint(size: Size.square(size), painter: _LogoPainter());
}

class _LogoPainter extends CustomPainter {
  @override
  void paint(Canvas canvas, Size s) {
    final k = s.width / 108;
    canvas.save(); canvas.scale(k);
    canvas.drawCircle(const Offset(54, 54), 26, Paint()..style = PaintingStyle.stroke..strokeWidth = 3.5..color = cyan);
    final n = Path()..moveTo(44, 66)..lineTo(44, 42)..lineTo(64, 66)..lineTo(64, 42);
    canvas.drawPath(n, Paint()..style = PaintingStyle.stroke..strokeWidth = 6..strokeCap = StrokeCap.round..strokeJoin = StrokeJoin.round
      ..shader = const LinearGradient(colors: [blue, cyan]).createShader(const Rect.fromLTWH(44, 42, 20, 24)));
    canvas.drawCircle(const Offset(72.4, 35.6), 3, Paint()..color = Colors.white);
    canvas.restore();
  }
  @override
  bool shouldRepaint(_) => false;
}

class Avatar extends StatelessWidget {
  final String? url; final String name; final double radius;
  const Avatar({super.key, this.url, required this.name, this.radius = 24});
  @override
  Widget build(BuildContext c) {
    final u = Api.mediaUrl(url);
    final initial = name.trim().isEmpty ? '?' : String.fromCharCode(name.trim().runes.first).toUpperCase();
    return CircleAvatar(radius: radius, backgroundColor: blue.withOpacity(.35),
        backgroundImage: u == null ? null : NetworkImage(u),
        onBackgroundImageError: u == null ? null : (_, __) {},
        child: u == null ? Text(initial, style: TextStyle(fontSize: radius * .8, fontWeight: FontWeight.w600)) : null);
  }
}

class PrimaryButton extends StatelessWidget {
  final String label; final IconData? icon; final VoidCallback? onPressed; final bool busy;
  const PrimaryButton({super.key, required this.label, this.icon, this.onPressed, this.busy = false});
  @override
  Widget build(BuildContext c) => FilledButton.icon(
      onPressed: busy ? null : onPressed,
      icon: busy ? const SizedBox(width: 18, height: 18, child: CircularProgressIndicator(strokeWidth: 2)) : Icon(icon ?? Icons.arrow_forward),
      label: Text(label));
}

class RoundButton extends StatelessWidget {
  final IconData icon; final String label; final VoidCallback? onTap; final Color? color; final bool active; final double size;
  const RoundButton({super.key, required this.icon, required this.label, this.onTap, this.color, this.active = false, this.size = 60});
  @override
  Widget build(BuildContext c) => Semantics(button: true, enabled: onTap != null, label: label, excludeSemantics: true, child: Column(mainAxisSize: MainAxisSize.min, children: [
        Material(color: color ?? (active ? Colors.white : Colors.white24), shape: const CircleBorder(),
            child: InkWell(customBorder: const CircleBorder(), onTap: onTap,
                child: SizedBox(width: size, height: size, child: Icon(icon, color: active && color == null ? navy : Colors.white)))),
        const SizedBox(height: 6),
        Text(label, style: const TextStyle(fontSize: 12), textAlign: TextAlign.center),
      ]));
}

/// mm:ss (or h:mm:ss) since [since]; ticks every second.
class CallDuration extends StatefulWidget {
  final DateTime? since; final TextStyle? style;
  const CallDuration({super.key, required this.since, this.style});
  @override State<CallDuration> createState() => _CD();
}
class _CD extends State<CallDuration> {
  Timer? _t;
  @override void initState() { super.initState(); _t = Timer.periodic(const Duration(seconds: 1), (_) => mounted ? setState(() {}) : null); }
  @override void dispose() { _t?.cancel(); super.dispose(); }
  @override
  Widget build(BuildContext c) {
    final d = widget.since == null ? Duration.zero : DateTime.now().difference(widget.since!);
    String two(int n) => n.toString().padLeft(2, '0');
    final s = d.inHours > 0 ? '${d.inHours}:${two(d.inMinutes % 60)}:${two(d.inSeconds % 60)}' : '${two(d.inMinutes)}:${two(d.inSeconds % 60)}';
    return Text(s, style: widget.style);
  }
}

void snack(BuildContext c, String m) => ScaffoldMessenger.of(c).showSnackBar(SnackBar(content: Text(m)));

String errorText(BuildContext c, Object e) {
  if (e is ApiException) return e.status == 0 ? c.tr('error_network') : (e.status == 409 ? c.tr('username_taken') : c.tr('error_generic'));
  return c.tr('error_generic');
}

/// Runs [f]; on failure shows a localized snack bar and returns null.
Future<T?> guarded<T>(BuildContext c, Future<T> Function() f) async {
  try { return await f(); } catch (e) { if (c.mounted) snack(c, errorText(c, e)); return null; }
}

class ErrorRetry extends StatelessWidget {
  final String message; final VoidCallback onRetry;
  const ErrorRetry({super.key, required this.message, required this.onRetry});
  @override
  Widget build(BuildContext c) => Center(child: Column(mainAxisSize: MainAxisSize.min, children: [
        Text(message, textAlign: TextAlign.center), const SizedBox(height: 12),
        OutlinedButton(onPressed: onRetry, child: Text(c.tr('retry')))]));
}

class Perms {
  /// Requests what a call needs. Returns false if mic (or camera for video) is denied.
  static Future<bool> forCall(bool video) async {
    final r = await [Permission.microphone, if (video) Permission.camera, Permission.notification, Permission.bluetoothConnect].request();
    return r[Permission.microphone]?.isGranted == true && (!video || r[Permission.camera]?.isGranted == true);
  }
  static Future<void> explainDenied(BuildContext c) => showDialog(context: c, builder: (d) => AlertDialog(
      content: Text(c.tr('perm_needed')),
      actions: [TextButton(onPressed: () => Navigator.pop(d), child: Text(c.tr('cancel'))),
        TextButton(onPressed: () { openAppSettings(); Navigator.pop(d); }, child: Text(c.tr('open_settings')))]));
}

class UserTile extends StatelessWidget {
  final Map user; final VoidCallback? onTap; final Widget? trailing;
  const UserTile({super.key, required this.user, this.onTap, this.trailing});
  @override
  Widget build(BuildContext c) {
    final name = (user['display_name'] ?? '').toString();
    return ListTile(onTap: onTap, trailing: trailing,
        leading: Avatar(url: user['avatar_url'], name: name.isEmpty ? '${user['username']}' : name),
        title: Text(name.isEmpty ? '@${user['username']}' : name),
        subtitle: Text('@${user['username']}', textDirection: TextDirection.ltr));
  }
}

String fmtTime(String iso) {
  final d = DateTime.parse(iso).toLocal();
  String two(int n) => n.toString().padLeft(2, '0');
  return '${d.year}-${two(d.month)}-${two(d.day)} ${two(d.hour)}:${two(d.minute)}';
}

/// Signal indicator for call quality (0 poor, 1 fair, 2 good) - icon + color, never color alone.
class QualityIndicator extends StatelessWidget {
  final int quality; const QualityIndicator(this.quality, {super.key});
  @override
  Widget build(BuildContext c) {
    final icons = [Icons.signal_cellular_alt_1_bar, Icons.signal_cellular_alt_2_bar, Icons.signal_cellular_alt];
    final colors = [danger, Colors.amber, success];
    final labels = ['quality_poor', 'quality_fair', 'quality_good'];
    return Semantics(label: c.tr(labels[quality.clamp(0, 2)]), child: Icon(icons[quality.clamp(0, 2)], color: colors[quality.clamp(0, 2)], size: 20));
  }
}
