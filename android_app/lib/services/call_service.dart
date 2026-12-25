import 'dart:async';
import 'dart:convert';
import 'dart:math';
import 'package:flutter/foundation.dart';
import 'package:flutter_webrtc/flutter_webrtc.dart';
import 'package:uuid/uuid.dart';
import 'package:web_socket_channel/web_socket_channel.dart';
import 'api.dart';
import 'endpoints.dart';
import 'network_settings.dart';
import 'sdp_tools.dart';

/// One-to-one WebRTC call over the NEXORA signaling WebSocket.
/// V1 API (connect/call/accept/reject/hangUp/mute/cameraOff/switchCamera/speaker/stats, remote/incoming/state streams)
/// is preserved; V2 adds reconnection, ICE restart, candidate buffering, adaptive video quality and an events stream.
class CallService {
  WebSocketChannel? _ws;
  RTCPeerConnection? _pc;
  MediaStream? local;
  MediaStream? remoteStream;
  String? callId;
  bool video = false;
  bool isCaller = false;
  bool testMode = false;                      // connectivity test: data channel only, no microphone/camera
  RTCDataChannel? _dc;
  final testResult = StreamController<Map>.broadcast();
  DateTime? _t0; int? _setupMs; Timer? _pingTimer;
  final _pings = <int, int>{}; final _rtts = <double>[];
  DateTime? connectedAt;
  bool signalingUp = false;

  final remote = StreamController<MediaStream>.broadcast();
  final incoming = StreamController<Map>.broadcast();
  final state = StreamController<String>.broadcast(); // connecting|connected|disconnected|failed|ended
  final events = StreamController<Map>.broadcast();   // call.failed|call.reject|call.end|error|auth.expired
  final signaling = StreamController<bool>.broadcast();
  final statsStream = StreamController<Map<String, double>>.broadcast();
  Map<String, double> lastStats = {};

  Map? _pendingOffer;
  List _servers = [];
  bool _relayOnly = false, _videoSuspended = false, _userCameraOff = false;
  int _goodForResume = 0;
  bool get videoSuspended => _videoSuspended;
  final List<RTCIceCandidate> _iceBuffer = [];
  bool _remoteSet = false, _negotiated = false, _disposed = false;
  int _backoff = 1, _videoLevel = 0, _goodPolls = 0, _prevLost = 0, _prevRecv = 0;
  Timer? _statsTimer, _reconnectTimer, _disconnectTimer;
  static const _levels = [(1500, 1.0, 30), (800, 1.5, 24), (400, 2.0, 15), (200, 4.0, 10)]; // (kbps, scaleDown, fps)

  // ---------- signaling socket ----------
  Future<void> connect() async { _disposed = false; await _open(); }

  Future<void> _open() async {
    if (_disposed || signalingUp) return;
    if (await Api.access == null) return;
    final String ticket;
    try { ticket = await Api.wsTicket(); }   // also refreshes an expired access token; an outage is NOT a logout
    on ApiException catch (e) {
      if (e.status == 401) { events.add({'type': 'auth.expired'}); return; }
      Endpoints.failWs(); _scheduleReconnect(); return;
    }
    final ws = WebSocketChannel.connect(Uri.parse(Endpoints.wsUrl(ticket, ticket: true)));
    _ws = ws;
    try { await ws.ready; }
    catch (_) {  // handshake refused: expired token (4401) or network down
      if (_ws == ws) _ws = null;
      Endpoints.failWs();   // try the next signaling endpoint on the next attempt
      if (await Api.refreshOutcome() == RefreshOutcome.rejected) { events.add({'type': 'auth.expired'}); return; }
      _scheduleReconnect(); return;
    }
    _setSignaling(true); _backoff = 1;
    ws.stream.listen((raw) { try { _onMsg(Map<String, dynamic>.from(jsonDecode(raw))); } catch (e) { debugPrint('bad ws message: $e'); } },
        onDone: () => _onWsClosed(ws), onError: (_) => _onWsClosed(ws));
  }

  void _setSignaling(bool up) { if (signalingUp != up) { signalingUp = up; signaling.add(up); } }

  void _onWsClosed(WebSocketChannel ws) {
    if (_ws != ws) return;
    _ws = null; _setSignaling(false);
    if (!_disposed) _scheduleReconnect();
  }

  void _scheduleReconnect() {
    _reconnectTimer?.cancel();
    _reconnectTimer = Timer(Duration(milliseconds: _backoff * 1000 + Random().nextInt(800)), _open);   // exponential backoff + jitter
    _backoff = (_backoff * 2).clamp(1, 30);
  }

  /// Call when connectivity changes or the app resumes.
  void onNetworkChange() {
    if (_disposed) return;
    if (!signalingUp) { _backoff = 1; _reconnectTimer?.cancel(); _open(); }
    if (_pc != null && connectedAt != null) _pc!.restartIce(); // caller renegotiates via onRenegotiationNeeded
  }

  void dispose() {
    _disposed = true; _reconnectTimer?.cancel(); _statsTimer?.cancel(); _disconnectTimer?.cancel();
    _ws?.sink.close(); _ws = null; _setSignaling(false);
  }

  void _send(Map m) { try { _ws?.sink.add(jsonEncode(m)); } catch (_) {} }

  // ---------- peer connection ----------
  Future<void> _setup(bool isVideo, {bool test = false}) async {
    video = isVideo; testMode = test; _setupMs = null; _pings.clear(); _rtts.clear();
    _remoteSet = false; _negotiated = false; _iceBuffer.clear(); _videoLevel = 0; _goodPolls = 0; _prevLost = _prevRecv = 0;
    _servers = await Api.iceServers();
    _relayOnly = NetworkSettings.relayOnly; _videoSuspended = false; _userCameraOff = false; _goodForResume = 0;
    _pc = await createPeerConnection(NetworkSettings.iceConfiguration(_servers, relay: _relayOnly));
    if (!test) {
      local = await navigator.mediaDevices.getUserMedia({
        'audio': {'echoCancellation': true, 'noiseSuppression': true, 'autoGainControl': true},
        'video': isVideo ? {'facingMode': 'user', 'width': 1280, 'height': 720, 'frameRate': 30} : false});
      for (final t in local!.getTracks()) { await _pc!.addTrack(t, local!); }
    }
    _pc!.onDataChannel = (ch) { _dc = ch; _wireDc(); };
    if (test && isCaller) { _dc = await _pc!.createDataChannel('diag', RTCDataChannelInit()..ordered = false..maxRetransmits = 0); _wireDc(); }
    _pc!.onTrack = (e) { if (e.streams.isNotEmpty) { remoteStream = e.streams.first; remote.add(remoteStream!); } };
    _pc!.onIceCandidate = (c) => _send({'type': 'call.ice', 'call_id': callId, 'candidate': c.toMap()});
    _pc!.onRenegotiationNeeded = () { if (isCaller && _negotiated) _renegotiate(); };
    _pc!.onConnectionState = (s) {
      if (s == RTCPeerConnectionState.RTCPeerConnectionStateConnected) {
        _disconnectTimer?.cancel(); connectedAt ??= DateTime.now(); _setupMs ??= _t0 == null ? null : DateTime.now().difference(_t0!).inMilliseconds; _startStats(); state.add('connected');
      } else if (s == RTCPeerConnectionState.RTCPeerConnectionStateDisconnected) {
        state.add('disconnected');
        _disconnectTimer?.cancel();
        _disconnectTimer = Timer(const Duration(seconds: 4), () => _pc?.restartIce());
      } else if (s == RTCPeerConnectionState.RTCPeerConnectionStateFailed) {
        state.add('failed'); _fallbackToRelay(); _pc?.restartIce();
      }
    };
  }

  Future<void> call(String username, {required bool video, bool test = false}) async {
    callId = const Uuid().v4(); isCaller = true; _t0 = DateTime.now();
    state.add('connecting');
    await _setup(video, test: test);
    final offer = await _pc!.createOffer();
    offer.sdp = SdpTools.tuneOpus(offer.sdp!);
    await _pc!.setLocalDescription(offer);
    _negotiated = true;
    _send({'type': 'call.invite', 'call_id': callId, 'to': username, 'kind': test ? 'test' : (video ? 'video' : 'voice'), 'sdp': offer.sdp});
  }

  Future<void> accept() async {
    final o = _pendingOffer!; isCaller = false; _t0 = DateTime.now();
    await _setup(o['kind'] == 'video', test: o['kind'] == 'test');
    await _pc!.setRemoteDescription(RTCSessionDescription(o['sdp'], 'offer'));
    _remoteSet = true; await _flushIce();
    final ans = await _pc!.createAnswer();
    ans.sdp = SdpTools.tuneOpus(ans.sdp!);
    await _pc!.setLocalDescription(ans);
    _negotiated = true;
    _send({'type': 'call.answer', 'call_id': callId, 'sdp': ans.sdp});
  }

  void reject() { _send({'type': 'call.reject', 'call_id': callId}); _reset(); }
  Future<void> hangUp() async { _send({'type': 'call.end', 'call_id': callId}); await _close(); }
  void mute(bool m) => local?.getAudioTracks().forEach((t) => t.enabled = !m);
  void cameraOff(bool off) { _userCameraOff = off; local?.getVideoTracks().forEach((t) => t.enabled = !off && !_videoSuspended); }
  Future<void> switchCamera() async { final v = local?.getVideoTracks(); if (v != null && v.isNotEmpty) await Helper.switchCamera(v.first); }
  Future<void> speaker(bool on) => Helper.setSpeakerphoneOn(on); // V1; V2 routes audio natively via Native.setAudioRoute
  Future<List<StatsReport>> stats() async => _pc?.getStats() ?? [];

  /// If no working path was found with policy 'all', retry gathering with TURN relay candidates only.
  Future<void> _fallbackToRelay() async {
    if (_relayOnly || _pc == null || _servers.isEmpty) return;
    _relayOnly = true;
    try { await _pc!.setConfiguration(NetworkSettings.iceConfiguration(_servers, relay: true)); } catch (e) { debugPrint('relay fallback failed: $e'); }
  }

  Future<void> _renegotiate() async {
    final o = await _pc!.createOffer();
    o.sdp = SdpTools.tuneOpus(o.sdp!);
    await _pc!.setLocalDescription(o);
    _send({'type': 'call.renegotiate', 'call_id': callId, 'sdp': o.sdp});
  }

  Future<void> _flushIce() async { for (final c in _iceBuffer) { await _pc?.addCandidate(c); } _iceBuffer.clear(); }

  // ---------- incoming signaling ----------
  Future<void> _onMsg(Map m) async {
    final id = m['call_id'];
    switch (m['type']) {
      case 'call.invite':
        if (callId == id && _pc != null) return;           // duplicate redelivery
        if (callId != null && _pc != null) return;          // already in a call (server also enforces busy)
        callId = id; _pendingOffer = m; incoming.add(m); break;
      case 'call.answer':
        if (id != callId) return;
        await _pc?.setRemoteDescription(RTCSessionDescription(m['sdp'], 'answer'));
        _remoteSet = true; await _flushIce(); break;
      case 'call.ice':
        if (id != callId) return;
        final c = m['candidate'];
        final cand = RTCIceCandidate(c['candidate'], c['sdpMid'], c['sdpMLineIndex']);
        if (_remoteSet) { await _pc?.addCandidate(cand); } else { _iceBuffer.add(cand); } break;
      case 'call.renegotiate':
        if (id != callId || _pc == null) return;
        await _pc!.setRemoteDescription(RTCSessionDescription(m['sdp'], 'offer'));
        final ans = await _pc!.createAnswer(); await _pc!.setLocalDescription(ans);
        _send({'type': 'call.renegotiate_answer', 'call_id': callId, 'sdp': ans.sdp}); break;
      case 'call.renegotiate_answer':
        if (id != callId) return;
        await _pc?.setRemoteDescription(RTCSessionDescription(m['sdp'], 'answer')); break;
      case 'call.reject': case 'call.end': case 'call.failed':
        if (id != callId) return;
        events.add(m); await _close(); break;
      case 'error': events.add(m); break;
    }
  }

  // ---------- connectivity test (data channel ping/echo over the real ICE/DTLS transport) ----------
  void _wireDc() {
    final dc = _dc!;
    dc.onDataChannelState = (s) { if (s == RTCDataChannelState.RTCDataChannelOpen && isCaller) _startPings(); };
    dc.onMessage = (m) {
      final t = m.text;
      if (t.startsWith('p:')) { dc.send(RTCDataChannelMessage('e:${t.substring(2)}')); }
      else if (t.startsWith('e:')) {
        final sent = _pings.remove(int.tryParse(t.substring(2)));
        if (sent != null) _rtts.add((DateTime.now().microsecondsSinceEpoch - sent) / 1000.0);
      } else if (t == 'done' && !isCaller) { _emitTestResult(); }
    };
  }

  void _startPings() {
    var seq = 0; _pingTimer?.cancel();
    _pingTimer = Timer.periodic(const Duration(milliseconds: 250), (t) {
      if (seq >= 20) {
        t.cancel();
        Future.delayed(const Duration(seconds: 2), () { _dc?.send(RTCDataChannelMessage('done')); _emitTestResult(sent: 20); });
        return;
      }
      _pings[seq] = DateTime.now().microsecondsSinceEpoch; _dc?.send(RTCDataChannelMessage('p:$seq')); seq++;
    });
  }

  Future<void> _emitTestResult({int sent = 0}) async {
    final reports = await _pc?.getStats() ?? [];
    final byId = {for (final r in reports) r.id: r};
    Map path = {};
    for (final r in reports) {
      final v = r.values;
      if (r.type == 'candidate-pair' && v['state'] == 'succeeded' && (v['nominated'] == true || v['selected'] == true || path.isEmpty)) {
        final l = byId[v['localCandidateId']]?.values, rm = byId[v['remoteCandidateId']]?.values;
        path = {'local': l?['candidateType'], 'remote': rm?['candidateType'], 'protocol': l?['protocol'], 'relayProtocol': l?['relayProtocol']};
      }
    }
    final r = List<double>.from(_rtts)..sort();
    testResult.add({'role': isCaller ? 'caller' : 'callee', 'setupMs': _setupMs, 'path': path, 'sent': sent, 'received': r.length,
      if (r.isNotEmpty) ...{'rttMin': r.first, 'rttAvg': r.reduce((a, b) => a + b) / r.length, 'rttMax': r.last}});
  }

  // ---------- statistics + adaptive quality ----------
  void _startStats() { _statsTimer?.cancel(); _statsTimer = Timer.periodic(const Duration(seconds: 3), (_) => _pollStats()); }
  double? _n(dynamic v) => v == null ? null : double.tryParse('$v');

  Future<void> _pollStats() async {
    final reports = await _pc?.getStats();
    if (reports == null) return;
    double? rtt, outKbps; int lost = 0, recv = 0;
    for (final r in reports) {
      final v = r.values;
      if (r.type == 'candidate-pair' && (v['nominated'] == true || v['state'] == 'succeeded') && v['currentRoundTripTime'] != null) {
        rtt = (_n(v['currentRoundTripTime']) ?? 0) * 1000;
        final b = _n(v['availableOutgoingBitrate']); if (b != null) outKbps = b / 1000;
      } else if (r.type == 'inbound-rtp') {
        lost += (_n(v['packetsLost']) ?? 0).toInt(); recv += (_n(v['packetsReceived']) ?? 0).toInt();
      }
    }
    final dl = lost - _prevLost, dr = recv - _prevRecv; _prevLost = lost; _prevRecv = recv;
    final loss = (dl + dr) > 0 ? 100.0 * dl / (dl + dr) : 0.0;
    final q = (loss > 8 || (rtt ?? 0) > 600) ? 0.0 : ((loss > 3 || (rtt ?? 0) > 300) ? 1.0 : 2.0);   // 0 poor, 1 fair, 2 good
    lastStats = {'rtt': rtt ?? -1, 'loss': loss.clamp(0, 100).toDouble(), 'bitrate': outKbps ?? -1, 'videoLevel': _videoLevel.toDouble(), 'quality': q, 'videoSuspended': _videoSuspended ? 1.0 : 0.0};
    statsStream.add(lastStats);
    if (video) { await _audioFirst(loss, rtt ?? 0, outKbps); await _adaptVideo(loss, rtt ?? 0); }
  }

  /// Voice has priority: when the link is too weak for video, pause the video track so the audio keeps its bandwidth,
  /// and resume once the link has been healthy for a while. A user who turned the camera off stays off.
  Future<void> _audioFirst(double loss, double rtt, double? outKbps) async {
    final severe = loss > 15 || rtt > 1500 || (outKbps != null && outKbps > 0 && outKbps < 120);
    final healthy = loss < 3 && rtt < 400 && (outKbps == null || outKbps < 0 || outKbps > 350);
    if (!_videoSuspended && severe) { _videoSuspended = true; _goodForResume = 0; local?.getVideoTracks().forEach((t) => t.enabled = false); }
    else if (_videoSuspended) {
      if (healthy && ++_goodForResume >= 5) { _videoSuspended = false; if (!_userCameraOff) local?.getVideoTracks().forEach((t) => t.enabled = true); }
      else if (!healthy) { _goodForResume = 0; }
    }
  }

  Future<void> _adaptVideo(double loss, double rtt) async {
    final poor = loss > 8 || rtt > 600, good = loss < 2 && rtt < 300;
    var lvl = _videoLevel;
    if (poor && lvl < _levels.length - 1) { lvl++; _goodPolls = 0; }
    else if (good && lvl > 0 && ++_goodPolls >= 3) { lvl--; _goodPolls = 0; }
    if (lvl == _videoLevel) return;
    _videoLevel = lvl;
    for (final s in await _pc!.getSenders()) {
      if (s.track?.kind != 'video') continue;
      final p = s.parameters;
      if (p.encodings == null || p.encodings!.isEmpty) continue;
      p.encodings![0].maxBitrate = _levels[lvl].$1 * 1000;
      p.encodings![0].scaleResolutionDownBy = _levels[lvl].$2;
      p.encodings![0].maxFramerate = _levels[lvl].$3;
      await s.setParameters(p);
    }
  }

  // ---------- teardown ----------
  void _reset() { callId = null; _pendingOffer = null; isCaller = false; connectedAt = null; _remoteSet = false; _negotiated = false; _iceBuffer.clear(); }

  Future<void> _close() async {
    _statsTimer?.cancel(); _disconnectTimer?.cancel(); _pingTimer?.cancel();
    try { await _dc?.close(); } catch (_) {} _dc = null; testMode = false;
    local?.getTracks().forEach((t) => t.stop());
    await _pc?.close(); _pc = null; local = null; remoteStream = null;
    _reset();
    state.add('ended');
  }
}
