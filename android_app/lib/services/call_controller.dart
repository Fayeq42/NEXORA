import 'dart:async';
import 'package:flutter/material.dart';
import 'package:connectivity_plus/connectivity_plus.dart';
import '../core/strings.dart';
import '../core/widgets.dart';
import '../screens/calls.dart';
import 'api.dart';
import 'app_state.dart';
import 'call_service.dart';
import 'native.dart';
import 'push_service.dart';

enum CallPhase { idle, outgoing, incoming, connecting, active, ended }

/// Single source of truth for the current call. Screens only render this and call its methods.
class CallController extends ChangeNotifier with WidgetsBindingObserver {
  static final CallController I = CallController._();
  CallController._();

  final svc = CallService();
  CallPhase phase = CallPhase.idle;
  String? callId;
  String peerUsername = '', peerName = '';
  String? peerAvatar;
  bool video = false, isIncoming = false, muted = false, cameraOff = false, reconnecting = false, poor = false, audioOnly = false;
  int quality = 2;   // 0 poor, 1 fair, 2 good
  bool isTest = false;      // connectivity-test session (no audio/video)
  Map? testResult;
  String route = 'earpiece', endKey = 'call_ended';
  List<String> routes = ['earpiece', 'speaker'];
  Map<String, double> stats = {};
  final historyTick = ValueNotifier<int>(0);
  AppLifecycleState lifecycle = AppLifecycleState.resumed;

  bool _started = false;
  String? _autoAnswerId;
  Timer? _failTimer;
  final List<StreamSubscription> _subs = [];
  DateTime? get connectedAt => svc.connectedAt;
  bool get signalingUp => svc.signalingUp;
  String get displayName => peerName.isNotEmpty ? peerName : '@$peerUsername';

  Future<void> start() async {
    if (_started) return;
    _started = true;
    WidgetsBinding.instance.addObserver(this);
    Native.init(onAction: _onNativeAction, onEnded: _onNativeEnded, onRoutes: _onRoutes);
    _subs.addAll([
      svc.incoming.stream.listen(_onInvite),
      svc.state.stream.listen(_onState),
      svc.events.stream.listen(_onEvent),
      svc.signaling.stream.listen((_) => notifyListeners()),
      svc.testResult.stream.listen((r) { testResult = r; notifyListeners(); }),
      svc.statsStream.stream.listen((s) { stats = s; quality = (s['quality'] ?? 2).toInt(); poor = quality == 0; audioOnly = (s['videoSuspended'] ?? 0) > 0; notifyListeners(); }),
      Connectivity().onConnectivityChanged.listen((_) => svc.onNetworkChange()),
    ]);
    await svc.connect();
    final p = await Native.pendingAction();
    if (p != null) _onNativeAction(p);
  }

  void stop() {
    for (final s in _subs) { s.cancel(); }
    _subs.clear(); svc.dispose(); _started = false;
    WidgetsBinding.instance.removeObserver(this);
    phase = CallPhase.idle; notifyListeners();
  }

  @override
  void didChangeAppLifecycleState(AppLifecycleState s) {
    lifecycle = s;
    if (s == AppLifecycleState.resumed && _started) { svc.onNetworkChange(); PushService.register(); }
  }

  // ---------- native -> Dart ----------
  void _onNativeAction(Map m) {
    if (m['action'] == 'answer') {
      if (phase == CallPhase.incoming && callId == m['call_id']) { accept(); } else { _autoAnswerId = m['call_id']; }
    }
  }
  void _onNativeEnded(Map m) {  // Decline/hang-up from notification, headset or system UI
    if (m['call_id'] != callId) return;
    if (phase == CallPhase.incoming) { reject(); }
    else if (phase != CallPhase.idle && phase != CallPhase.ended) { hangUp(); }
  }
  Future<void> _onRoutes(List<String> r) async {
    final hadBt = routes.contains('bluetooth');
    routes = r.isEmpty ? ['earpiece', 'speaker'] : r;
    if (phase == CallPhase.active || phase == CallPhase.connecting) {
      if (!hadBt && routes.contains('bluetooth')) { await setRoute('bluetooth'); }
      else if (!routes.contains(route)) { await setRoute(routes.contains('earpiece') ? 'earpiece' : 'speaker'); }
    }
    notifyListeners();
  }

  // ---------- signaling events ----------
  void _onInvite(Map m) {
    if (phase != CallPhase.idle) return;
    callId = m['call_id']; peerUsername = m['from_username'] ?? ''; peerName = m['from_name'] ?? ''; peerAvatar = m['from_avatar'];
    video = m['kind'] == 'video'; isTest = m['kind'] == 'test'; isIncoming = true; phase = CallPhase.incoming; _resetControls();
    notifyListeners();
    if (lifecycle != AppLifecycleState.resumed) {
      Native.showIncoming({'call_id': callId!, 'kind': m['kind'] ?? 'voice', 'from_username': peerUsername, 'from_name': peerName, 'decline_url': '', 'action_token': ''});
    }
    _push(const IncomingCallScreen());
    if (_autoAnswerId == callId) { _autoAnswerId = null; accept(); }
  }

  void _onState(String s) {
    switch (s) {
      case 'connected':
        _failTimer?.cancel(); reconnecting = false;
        if (phase != CallPhase.active) {
          final wasOutgoing = phase == CallPhase.outgoing;
          phase = CallPhase.active;
          if (!isTest) { Native.callAnswered(callId ?? '', displayName); _defaultRoute(); }
          if (wasOutgoing) _replace(isTest ? const ConnectivityTestScreen() : (video ? const VideoCallScreen() : const VoiceCallScreen()));
        }
        break;
      case 'disconnected': case 'failed':
        reconnecting = true;
        _failTimer ??= Timer(const Duration(seconds: 25), () { _failTimer = null; hangUp(reason: 'call_failed'); });
        break;
    }
    notifyListeners();
  }

  void _onEvent(Map m) {
    switch (m['type']) {
      case 'call.failed':
        _finish(const {'busy': 'busy', 'unavailable': 'unavailable', 'offline': 'unreachable', 'no_answer': 'no_answer'}[m['reason']] ?? 'call_failed');
      case 'call.reject': _finish('declined');
      case 'call.end':
        if (phase == CallPhase.incoming) {  // caller gave up / ring timeout
          Native.showMissed(callId ?? '', peerName, peerUsername);
          _finish('missed_call');
        } else { _finish('call_ended'); }
      case 'auth.expired': AppState.I.sessionExpired = true; AppState.I.signOut();
    }
  }

  // ---------- user actions ----------
  Future<bool> dial(String username, String name, String? avatar, {required bool withVideo}) async {
    if (phase != CallPhase.idle) return false;
    final ctx = navigatorKey.currentContext;
    if (!await Perms.forCall(withVideo)) { if (ctx != null && ctx.mounted) Perms.explainDenied(ctx); return false; }
    peerUsername = username; peerName = name; peerAvatar = avatar; video = withVideo; isIncoming = false;
    phase = CallPhase.outgoing; _resetControls(); notifyListeners();
    _push(const OutgoingCallScreen());
    try {
      await svc.call(username, video: withVideo);
      callId = svc.callId;
      isTest = false;
      Native.startOutgoing(callId!, username, name, withVideo ? 'video' : 'voice');
      Native.startCallService(callId!, name, withVideo);   // Android 14+: foreground service for mic/camera in background
    } catch (_) { _finish('call_failed'); return false; }
    return true;
  }

  Future<void> accept() async {
    if (phase != CallPhase.incoming) return;
    if (isTest) {   // no microphone/camera/foreground service needed
      phase = CallPhase.connecting; notifyListeners(); _replace(const ConnectivityTestScreen());
      try { await svc.accept(); } catch (_) { hangUp(reason: 'call_failed'); }
      return;
    }
    if (!await Perms.forCall(video)) {
      reject(); final c = navigatorKey.currentContext; if (c != null && c.mounted) Perms.explainDenied(c); return;
    }
    phase = CallPhase.connecting; notifyListeners();
    Native.startCallService(callId ?? '', displayName, video);
    _replace(video ? const VideoCallScreen() : const VoiceCallScreen());
    try { await svc.accept(); Native.callAnswered(callId ?? '', displayName); } catch (_) { hangUp(reason: 'call_failed'); }
  }

  void reject() { if (phase != CallPhase.incoming) return; svc.reject(); _finish('declined', silent: true); }

  Future<void> hangUp({String reason = 'call_ended'}) async {
    if (phase == CallPhase.idle || phase == CallPhase.ended) return;
    await svc.hangUp(); _finish(reason);
  }

  /// Real WebRTC session with another NEXORA user over the normal signaling + TURN path, carrying only test packets.
  Future<bool> dialTest(String username, String name, String? avatar) async {
    if (phase != CallPhase.idle) return false;
    peerUsername = username.replaceFirst('@', '').trim().toLowerCase(); peerName = name; peerAvatar = avatar;
    video = false; isIncoming = false; isTest = true; phase = CallPhase.outgoing; _resetControls(); notifyListeners();
    _push(const OutgoingCallScreen());
    try { await svc.call(peerUsername, video: false, test: true); callId = svc.callId; }
    catch (_) { _finish('call_failed'); return false; }
    return true;
  }

  void toggleMute() { muted = !muted; svc.mute(muted); notifyListeners(); }
  void toggleCamera() { cameraOff = !cameraOff; svc.cameraOff(cameraOff); notifyListeners(); }
  Future<void> flipCamera() => svc.switchCamera();
  Future<void> setRoute(String r) async { if (await Native.setAudioRoute(r)) { route = r; notifyListeners(); } }

  // ---------- helpers ----------
  void _resetControls() { testResult = null; muted = false; cameraOff = false; reconnecting = false; poor = false; audioOnly = false; quality = 2; stats = {}; }
  Future<void> _defaultRoute() async {
    routes = await Native.audioRoutes();
    await setRoute(routes.contains('bluetooth') ? 'bluetooth' : (video ? 'speaker' : 'earpiece'));
  }

  void _finish(String key, {bool silent = false}) {
    if (phase == CallPhase.idle || phase == CallPhase.ended) return;
    _failTimer?.cancel(); _failTimer = null;
    final id = callId ?? '';
    Native.endCall(id); Native.dismissIncoming(id); Native.resetAudio(); Native.stopCallService();
    endKey = key; phase = CallPhase.ended; historyTick.value++; notifyListeners();
    if (silent) { _toIdle(); } else { Timer(const Duration(milliseconds: 1600), _toIdle); }
  }

  void _toIdle() {
    phase = CallPhase.idle; callId = null; isIncoming = false; isTest = false; _autoAnswerId = null;
    navigatorKey.currentState?.popUntil((r) => r.settings.name != 'call');
    Native.clearLockScreenFlags();  // hides the app again if the call woke a locked phone
    notifyListeners();
  }

  void _push(Widget w) => navigatorKey.currentState?.push(MaterialPageRoute(settings: const RouteSettings(name: 'call'), builder: (_) => w));
  void _replace(Widget w) => navigatorKey.currentState?.pushReplacement(MaterialPageRoute(settings: const RouteSettings(name: 'call'), builder: (_) => w));
}
