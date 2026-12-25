import 'dart:async';
import 'dart:ui' show FontFeature;
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_webrtc/flutter_webrtc.dart';
import '../core/strings.dart';
import '../core/theme.dart';
import '../core/widgets.dart';
import '../services/call_controller.dart';

String _status(BuildContext c, CallController k) {
  switch (k.phase) {
    case CallPhase.outgoing: return c.tr('calling');
    case CallPhase.connecting: return c.tr('connecting');
    case CallPhase.ended: return c.tr(k.endKey);
    case CallPhase.incoming: return c.tr(k.isTest ? 'incoming_test' : (k.video ? 'incoming_video' : 'incoming_voice'));
    default: return k.reconnecting ? c.tr('reconnecting') : (k.poor ? c.tr('poor_connection') : '');
  }
}

class _Header extends StatelessWidget {
  final CallController k; final double avatar; const _Header(this.k, {this.avatar = 56});
  @override
  Widget build(BuildContext c) {
    final st = _status(c, k);
    return Column(mainAxisSize: MainAxisSize.min, children: [
      Avatar(url: k.peerAvatar, name: k.displayName, radius: avatar), const SizedBox(height: 16),
      Text(k.displayName, style: Theme.of(c).textTheme.headlineSmall),
      Text('@${k.peerUsername}', textDirection: TextDirection.ltr, style: const TextStyle(color: cyan)),
      const SizedBox(height: 10),
      if (k.phase == CallPhase.active && st.isEmpty) Row(mainAxisSize: MainAxisSize.min, children: [
        CallDuration(since: k.connectedAt, style: const TextStyle(fontSize: 20, fontFeatures: [FontFeature.tabularFigures()])),
        const SizedBox(width: 8), QualityIndicator(k.quality)])
      else Text(st, style: TextStyle(fontSize: 16, color: k.reconnecting || k.poor ? Colors.amber : Colors.white70)),
      if (k.audioOnly && k.phase == CallPhase.active) Padding(padding: const EdgeInsets.only(top: 6), child: Text(c.tr('audio_only'), style: const TextStyle(color: Colors.amber, fontSize: 12))),
    ]);
  }
}

Widget _screen(Widget Function(BuildContext, CallController) b) => PopScope(canPop: false, child: Scaffold(body: NexoraBackground(
    child: SafeArea(child: ListenableBuilder(listenable: CallController.I, builder: (c, _) => b(c, CallController.I))))));

class IncomingCallScreen extends StatelessWidget {
  const IncomingCallScreen({super.key});
  @override
  Widget build(BuildContext context) => _screen((c, k) => Column(children: [
        const Spacer(flex: 2), _Header(k, avatar: 64), const Spacer(flex: 3),
        if (k.phase == CallPhase.incoming) Padding(padding: const EdgeInsets.symmetric(horizontal: 48, vertical: 40), child: Row(mainAxisAlignment: MainAxisAlignment.spaceBetween, children: [
          RoundButton(icon: Icons.call_end, label: c.tr('decline'), color: danger, size: 72, onTap: k.reject),
          RoundButton(icon: k.isTest ? Icons.network_check : (k.video ? Icons.videocam : Icons.call), label: c.tr('accept'), color: success, size: 72, onTap: k.accept)])),
      ]));
}

class OutgoingCallScreen extends StatelessWidget {
  const OutgoingCallScreen({super.key});
  @override
  Widget build(BuildContext context) => _screen((c, k) => Column(children: [
        const Spacer(flex: 2), _Header(k, avatar: 64), const Spacer(flex: 3),
        if (k.phase != CallPhase.ended) Padding(padding: const EdgeInsets.only(bottom: 40), child: RoundButton(icon: Icons.call_end, label: c.tr('end_call'), color: danger, size: 72, onTap: k.hangUp)),
      ]));
}

void _routeSheet(BuildContext c) {
  final k = CallController.I;
  const icons = {'earpiece': Icons.phone_in_talk, 'speaker': Icons.volume_up, 'bluetooth': Icons.bluetooth_audio, 'wired': Icons.headset};
  showModalBottomSheet(context: c, backgroundColor: navy2, builder: (ctx) => SafeArea(child: Column(mainAxisSize: MainAxisSize.min, children: [
    Padding(padding: const EdgeInsets.all(16), child: Text(c.tr('audio_output'), style: Theme.of(c).textTheme.titleMedium)),
    for (final r in k.routes.where(icons.containsKey)) ListTile(leading: Icon(icons[r]), title: Text(c.tr(r)), trailing: k.route == r ? const Icon(Icons.check, color: cyan) : null,
        onTap: () { k.setRoute(r); Navigator.pop(ctx); }),
  ])));
}

class VoiceCallScreen extends StatelessWidget {
  const VoiceCallScreen({super.key});
  @override
  Widget build(BuildContext context) => _screen((c, k) => Column(children: [
        const Spacer(flex: 2), _Header(k, avatar: 64), const Spacer(flex: 3),
        if (k.phase != CallPhase.ended) Padding(padding: const EdgeInsets.fromLTRB(24, 0, 24, 40), child: Row(mainAxisAlignment: MainAxisAlignment.spaceEvenly, children: [
          RoundButton(icon: k.muted ? Icons.mic_off : Icons.mic, label: c.tr(k.muted ? 'unmute' : 'mute'), active: k.muted, onTap: k.toggleMute),
          RoundButton(icon: k.route == 'bluetooth' ? Icons.bluetooth_audio : (k.route == 'speaker' ? Icons.volume_up : Icons.phone_in_talk), label: c.tr(k.route),
              active: k.route != 'earpiece', onTap: () => k.routes.length > 2 ? _routeSheet(c) : k.setRoute(k.route == 'speaker' ? 'earpiece' : 'speaker')),
          RoundButton(icon: Icons.call_end, label: c.tr('end_call'), color: danger, onTap: k.hangUp)])),
      ]));
}

class VideoCallScreen extends StatefulWidget { const VideoCallScreen({super.key}); @override State<VideoCallScreen> createState() => _V(); }
class _V extends State<VideoCallScreen> {
  final remote = RTCVideoRenderer(), local = RTCVideoRenderer();
  StreamSubscription? _sub; bool _front = true, _ready = false;

  @override
  void initState() { super.initState(); _init(); }
  Future<void> _init() async {
    await remote.initialize(); await local.initialize();
    final svc = CallController.I.svc;
    local.srcObject = svc.local; remote.srcObject = svc.remoteStream;
    _sub = svc.remote.stream.listen((s) { if (mounted) setState(() => remote.srcObject = s); });
    if (mounted) setState(() => _ready = true);
  }
  @override
  void dispose() { _sub?.cancel(); remote.srcObject = null; local.srcObject = null; remote.dispose(); local.dispose(); super.dispose(); }

  @override
  Widget build(BuildContext context) => PopScope(canPop: false, child: Scaffold(backgroundColor: Colors.black, body: ListenableBuilder(listenable: CallController.I, builder: (c, _) {
        final k = CallController.I; final st = _status(c, k);
        return Stack(fit: StackFit.expand, children: [
          if (_ready) RTCVideoView(remote, objectFit: RTCVideoViewObjectFit.RTCVideoViewObjectFitCover),
          ValueListenableBuilder<RTCVideoValue>(valueListenable: remote, builder: (_, v, __) => v.width > 0 ? const SizedBox.shrink()
              : NexoraBackground(child: Center(child: _Header(k)))),
          SafeArea(child: Column(children: [
            Padding(padding: const EdgeInsets.all(12), child: Row(children: [
              Expanded(child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                Text(k.displayName, style: const TextStyle(fontSize: 18, fontWeight: FontWeight.w600, shadows: [Shadow(blurRadius: 6)])),
                if (k.phase == CallPhase.active && st.isEmpty) Row(children: [CallDuration(since: k.connectedAt), const SizedBox(width: 8), QualityIndicator(k.quality)]) else Text(st, style: const TextStyle(color: Colors.amber)),
                if (k.audioOnly && k.phase == CallPhase.active) Text(c.tr('audio_only'), style: const TextStyle(color: Colors.amber, fontSize: 12))])),
              if (_ready) SizedBox(width: 110, height: 150, child: ClipRRect(borderRadius: BorderRadius.circular(14), child: k.cameraOff
                  ? Container(color: navy2, child: const Icon(Icons.videocam_off))
                  : RTCVideoView(local, mirror: _front, objectFit: RTCVideoViewObjectFit.RTCVideoViewObjectFitCover)))])),
            const Spacer(),
            if (k.phase != CallPhase.ended) Padding(padding: const EdgeInsets.fromLTRB(12, 0, 12, 28), child: Row(mainAxisAlignment: MainAxisAlignment.spaceEvenly, children: [
              RoundButton(size: 52, icon: k.muted ? Icons.mic_off : Icons.mic, label: c.tr(k.muted ? 'unmute' : 'mute'), active: k.muted, onTap: k.toggleMute),
              RoundButton(size: 52, icon: k.cameraOff ? Icons.videocam_off : Icons.videocam, label: c.tr(k.cameraOff ? 'camera_off' : 'camera'), active: k.cameraOff, onTap: k.toggleCamera),
              RoundButton(size: 52, icon: Icons.flip_camera_android, label: c.tr('flip_camera'), onTap: k.cameraOff ? null : () { setState(() => _front = !_front); k.flipCamera(); }),
              RoundButton(size: 52, icon: k.route == 'bluetooth' ? Icons.bluetooth_audio : (k.route == 'speaker' ? Icons.volume_up : Icons.phone_in_talk), label: c.tr(k.route),
                  active: k.route != 'earpiece', onTap: () => k.routes.length > 2 ? _routeSheet(c) : k.setRoute(k.route == 'speaker' ? 'earpiece' : 'speaker')),
              RoundButton(size: 52, icon: Icons.call_end, label: c.tr('end_call'), color: danger, onTap: k.hangUp)])),
          ])),
        ]);
      })));
}

/// Result of a connectivity-test session: what path the data actually took between the two phones.
class ConnectivityTestScreen extends StatelessWidget {
  const ConnectivityTestScreen({super.key});
  String _ms(num? v) => v == null ? '—' : v.toStringAsFixed(0);
  @override
  Widget build(BuildContext context) => _screen((c, k) {
        final r = k.testResult; final path = (r?['path'] as Map?) ?? {};
        final relayed = path['local'] == 'relay' || path['remote'] == 'relay';
        final rows = r == null ? <Widget>[] : [
          _kv(c.tr('test_setup'), r['setupMs'] == null ? '—' : '${r['setupMs']} ms'),
          _kv(c.tr('test_path'), path.isEmpty ? '—' : '${c.tr(relayed ? 'test_relayed' : 'test_direct')}\n${path['local']} ↔ ${path['remote']} · ${path['relayProtocol'] ?? path['protocol'] ?? '?'}'),
          if (r['role'] == 'caller') ...[
            _kv(c.tr('test_rtt'), '${_ms(r['rttMin'])} / ${_ms(r['rttAvg'])} / ${_ms(r['rttMax'])} ms'),
            _kv(c.tr('test_loss'), '${(r['sent'] ?? 0) - (r['received'] ?? 0)} / ${r['sent']}')],
        ];
        return Padding(padding: const EdgeInsets.all(24), child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          const SizedBox(height: 16), Text(c.tr('test_title'), style: Theme.of(c).textTheme.headlineSmall, textAlign: TextAlign.center),
          Text(k.displayName, textAlign: TextAlign.center, style: const TextStyle(color: cyan)), const SizedBox(height: 24),
          if (k.phase == CallPhase.ended) Text(c.tr(k.endKey), textAlign: TextAlign.center)
          else if (r == null) Column(children: [const CircularProgressIndicator(), const SizedBox(height: 12), Text(c.tr(k.phase == CallPhase.active ? 'test_running' : 'test_waiting'))])
          else ...[Row(children: [const Icon(Icons.check_circle, color: success), const SizedBox(width: 8), Text(c.tr('test_done'))]), const SizedBox(height: 12), ...rows],
          const Spacer(),
          Text(c.tr('test_note'), style: const TextStyle(fontSize: 12, color: Colors.white60)), const SizedBox(height: 12),
          if (r != null) OutlinedButton.icon(icon: const Icon(Icons.copy), label: Text(c.tr('copy_report')), onPressed: () {
            Clipboard.setData(ClipboardData(text: 'NEXORA connectivity test ${DateTime.now().toUtc().toIso8601String()}\n$r')); snack(c, c.tr('report_copied')); }),
          const SizedBox(height: 8),
          PrimaryButton(label: c.tr('test_close'), icon: Icons.check, onPressed: k.phase == CallPhase.ended ? null : k.hangUp),
        ]));
      });
  Widget _kv(String a, String b) => Padding(padding: const EdgeInsets.symmetric(vertical: 6), child: Row(crossAxisAlignment: CrossAxisAlignment.start, children: [
        Expanded(flex: 2, child: Text(a, style: const TextStyle(color: Colors.white70))), Expanded(flex: 3, child: Text(b, textDirection: TextDirection.ltr))]));
}
