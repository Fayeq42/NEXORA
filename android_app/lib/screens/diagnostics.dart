import 'dart:async';
import 'dart:io';
import 'package:connectivity_plus/connectivity_plus.dart';
import 'package:flutter/material.dart';
import 'package:flutter/services.dart';
import 'package:flutter_webrtc/flutter_webrtc.dart';
import '../core/strings.dart';
import '../core/theme.dart';
import '../core/widgets.dart';
import '../services/api.dart';
import '../services/call_controller.dart';
import '../services/endpoints.dart';
import '../services/native.dart';
import '../services/push_service.dart';
import '../services/reachability.dart';
import '../services/stun_probe.dart';
import 'about.dart';

enum _St { running, ok, fail, info }
class _Row { String label; _St st; String detail; _Row(this.label, this.st, [this.detail = '']); }

/// Real connectivity checks from THIS phone on its CURRENT network; nothing is simulated. Reports never contain
/// credentials, tokens or e-mail addresses. A passing connect/handshake check is NOT proof that a call works:
/// only the "test call setup" with a second device exercises the whole path. See NETWORK_DIAGNOSTICS.md.
class DiagnosticsScreen extends StatefulWidget {
  final bool signedOut;   // from the sign-in screen: only checks that need no account
  const DiagnosticsScreen({super.key, this.signedOut = false});
  @override State<DiagnosticsScreen> createState() => _D();
}

class _D extends State<DiagnosticsScreen> {
  final rows = <_Row>[];
  final report = <String, Map<String, dynamic>>{};
  final testUser = TextEditingController();
  List<String> candTypes = [];
  String networkType = 'unknown', advice = '', _nt = 'other';
  bool running = false;

  _Row _add(String label, [_St st = _St.running, String d = '']) { final r = _Row(label, st, d); setState(() => rows.add(r)); return r; }
  void _section(String title) => setState(() => rows.add(_Row('— $title —', _St.info)));
  void _done(_Row r, bool ok, {String d = '', String? key, int? ms}) {
    setState(() { r.st = ok ? _St.ok : _St.fail; r.detail = d; });
    if (key != null) report[key] = {'ok': ok, if (ms != null) 'ms': ms};
  }
  Future<void> _staged(String label, String key, Future<ReachResult> Function() f) async {
    final r = _add(label); final res = await f();
    _done(r, res.ok, d: res.summary, key: key, ms: res.ok ? res.totalMs : null);
  }

  Future<void> _run() async {
    setState(() { running = true; rows.clear(); report.clear(); advice = ''; candTypes = []; });
    try { final c = await Connectivity().checkConnectivity(); networkType = c.map((e) => e.name).join('+'); } catch (_) {}
    _nt = networkType.contains('wifi') ? 'wifi' : (networkType.contains('mobile') ? 'mobile' : (networkType.contains('vpn') ? 'vpn' : 'other'));
    _add('${context.tr('diag_network')}: $networkType', _St.info);

    // 1. NEXORA API endpoints: layered, plus both IP families on the active endpoint
    _section(context.tr('diag_endpoint'));
    var apiOk = false;
    for (var i = 0; i < Endpoints.api.length; i++) {
      final b = Endpoints.api[i]; final r = _add(Uri.parse(b).host);
      final res = await Reachability.https('$b/healthz', okStatus: (s) => s == 200);
      _done(r, res.ok, d: res.summary, key: 'api_${i + 1}', ms: res.ok ? res.totalMs : null); apiOk |= res.ok;
    }
    await _staged('IPv4 · ${Uri.parse(Endpoints.base).host}', 'api_v4', () => Reachability.https('${Endpoints.base}/healthz', family: InternetAddressType.IPv4, okStatus: (s) => s == 200));
    await _staged('IPv6 · ${Uri.parse(Endpoints.base).host}', 'api_v6', () => Reachability.https('${Endpoints.base}/healthz', family: InternetAddressType.IPv6, okStatus: (s) => s == 200));

    // 2. Google sign-in and push infrastructure (Google reachability can differ per network and over time)
    _section('Google');
    await _staged(context.tr('diag_google_auth'), 'google_auth', () => Reachability.https('https://accounts.google.com/.well-known/openid-configuration', okStatus: (s) => s == 200));
    await _staged(context.tr('diag_google_certs'), 'google_certs', () => Reachability.https('https://www.googleapis.com/oauth2/v3/certs', okStatus: (s) => s == 200));
    for (final p in const [5228, 443]) { await _staged('${context.tr('diag_fcm')} · mtalk.google.com:$p', 'fcm_mtalk_$p', () => Reachability.tls('mtalk.google.com', p)); }
    await _staged('fcm.googleapis.com', 'fcm_api', () => Reachability.https('https://fcm.googleapis.com/', okStatus: (_) => true));
    _add(context.tr('diag_fcm_hint'), _St.info);

    if (widget.signedOut) { _add(context.tr('diag_signed_out'), _St.info); setState(() => running = false); return; }

    // 3. Signaling: real WebSocket upgrade with the real token on every endpoint
    _section(context.tr('diag_ws'));
    final urls = Endpoints.wsUrls('TICKET', ticket: true);
    for (var i = 0; i < urls.length; i++) {
      await _staged(Uri.parse(urls[i]).host, 'ws_${i + 1}', () async {
        try { return await Reachability.websocket(urls[i].replaceFirst('TICKET', await Api.wsTicket())); }   // tickets are single-use
        catch (_) { return ReachResult(urls[i], [const Stage('TICKET', false, 0, 'could not get a WebSocket ticket')]); }
      });
    }

    // 4. ICE servers, per-transport STUN binding and authenticated TURN allocation
    _section('STUN / TURN');
    List servers = [];
    final ic = _add(context.tr('diag_ice_config'));
    try { servers = await Api.iceServers(); _done(ic, servers.any((s) => s['username'] != null), d: '${servers.length}', key: 'ice_config'); } catch (_) { _done(ic, false, key: 'ice_config'); }
    final seen = <String>{}; var udpTurn = false, tcpTurn = false, tlsTurn = false;
    for (final s in servers) {
      final us = s['urls'] is List ? List<String>.from(s['urls']) : [s['urls'] as String];
      for (final url in us) {
        if (!seen.add(url)) continue;
        final u = IceUrl.parse(url); final b = _add('${u.isTurn ? 'TURN' : 'STUN'} ${u.label}'); final br = await StunProbe.binding(url);
        _done(b, br.ok, d: br.ok ? '${br.ms} ms${br.mapped != null ? ' · ${br.mapped}' : ''}' : (br.error ?? ''), key: 'binding_${u.proto}_${u.port}', ms: br.ok ? br.ms : null);
        if (u.isTurn && s['username'] != null) {
          final a = _add('TURN ${context.tr('diag_alloc')} ${u.label}'); final ar = await StunProbe.allocate(url, s['username'], s['credential']);
          _done(a, ar.ok, d: ar.ok ? '${ar.ms} ms' : (ar.error ?? ''), key: 'alloc_${u.proto}_${u.port}', ms: ar.ok ? ar.ms : null);
          if (ar.ok) { if (u.proto == 'udp') { udpTurn = true; } else if (u.proto == 'tcp') { tcpTurn = true; } else { tlsTurn = true; } }
        }
      }
    }
    if (seen.isNotEmpty) {
      final r6 = _add('IPv6 · ${IceUrl.parse(seen.first).host}'); final b6 = await StunProbe.binding(seen.first, family: InternetAddressType.IPv6);
      if (b6.ok) { _done(r6, true, d: '${b6.ms} ms', key: 'ipv6', ms: b6.ms); } else { setState(() { r6.st = _St.info; r6.detail = b6.error ?? ''; }); }
    }
    if (servers.isNotEmpty) { final g = _add(context.tr('diag_gather')); candTypes = (await _gather(servers)).toList()..sort(); _done(g, candTypes.isNotEmpty, d: candTypes.join(', '), key: 'gather'); }

    // 5. Push providers: what registered, and whether a real push actually arrives
    _section(context.tr('diag_providers'));
    for (final e in PushService.status.entries) { _add('${e.key}: ${context.tr(_statusKey(e.value))}', e.value == 'ok' ? _St.ok : _St.info); }
    final p = _add(context.tr('diag_push'));
    try {
      final before = await Native.lastPushTestAt(); final res = await Api.testPush();
      if (res['configured'] != true) { setState(() { p.st = _St.info; p.detail = context.tr('push_test_unconfigured'); }); }
      else { var got = false; for (var k = 0; k < 10 && !got; k++) { await Future.delayed(const Duration(seconds: 1)); got = (await Native.lastPushTestAt()) > before; }
        _done(p, got, d: got ? '' : context.tr('push_test_fail'), key: 'push'); }
    } catch (_) { _done(p, false, key: 'push'); }

    final hasTurn = servers.any((s) => s['username'] != null);
    setState(() { running = false; advice = !apiOk ? 'adv_no_signal' : !hasTurn ? 'adv_no_server' : udpTurn ? 'adv_ok' : (tcpTurn || tlsTurn) ? 'adv_udp_blocked' : 'adv_no_relay'; });
  }

  String _statusKey(String s) => switch (s) { 'ok' => 'push_status_ok', 'fail' => 'push_status_fail', 'not_configured' => 'push_status_not_configured', 'pending' => 'connecting', _ => 'push_status_none' };

  Future<Set<String>> _gather(List servers) async {
    final types = <String>{}; final done = Completer<void>(); RTCPeerConnection? pc;
    try {
      pc = await createPeerConnection({'iceServers': servers, 'sdpSemantics': 'unified-plan'});
      pc.onIceCandidate = (c) { final m = RegExp(r' typ (\w+)').firstMatch(c.candidate ?? ''); if (m != null) types.add(m.group(1)!); };
      pc.onIceGatheringState = (s) { if (s == RTCIceGatheringState.RTCIceGatheringStateComplete && !done.isCompleted) done.complete(); };
      await pc.createDataChannel('diag', RTCDataChannelInit());
      await pc.setLocalDescription(await pc.createOffer());
      await done.future.timeout(const Duration(seconds: 8), onTimeout: () {});
    } catch (_) {} finally { await pc?.close(); }
    return types;
  }

  String _text() {
    final b = StringBuffer('NEXORA $appVersion diagnostics · network=$networkType · ${DateTime.now().toUtc().toIso8601String()}\n');
    for (final r in rows) { b.writeln('[${r.st.name.toUpperCase()}] ${r.label}${r.detail.isEmpty ? '' : ' — ${r.detail}'}'); }
    if (candTypes.isNotEmpty) b.writeln('candidates: ${candTypes.join(',')}');
    return b.toString();
  }

  Future<void> _send() async {
    final ok = await guarded(context, () async { await Api.sendReport({'network_type': _nt, 'app_version': appVersion, 'candidate_types': candTypes, 'results': report}); return true; });
    if (ok == true && mounted) snack(context, context.tr('report_sent'));
  }

  Widget _trail(BuildContext c, _St s) => switch (s) {
        _St.running => const SizedBox(width: 20, height: 20, child: CircularProgressIndicator(strokeWidth: 2)),
        _St.ok => Row(mainAxisSize: MainAxisSize.min, children: [const Icon(Icons.check_circle, color: success), const SizedBox(width: 6), Text(c.tr('diag_pass'))]),
        _St.fail => Row(mainAxisSize: MainAxisSize.min, children: [const Icon(Icons.cancel, color: danger), const SizedBox(width: 6), Text(c.tr('diag_fail'))]),
        _St.info => const SizedBox.shrink(),
      };

  @override
  void dispose() { testUser.dispose(); super.dispose(); }

  @override
  Widget build(BuildContext c) => Scaffold(appBar: AppBar(title: Text(c.tr('diagnostics'))), body: NexoraBackground(child: ListView(padding: const EdgeInsets.all(16), children: [
        for (final r in rows) ListTile(dense: true, title: Text(r.label, textDirection: TextDirection.ltr), subtitle: r.detail.isEmpty ? null : Text(r.detail, textDirection: TextDirection.ltr), trailing: _trail(c, r.st)),
        if (advice.isNotEmpty) Card(color: navy2, child: Padding(padding: const EdgeInsets.all(14), child: Text(c.tr(advice)))),
        Padding(padding: const EdgeInsets.symmetric(vertical: 8), child: Text(c.tr('diag_hint_turn'), style: const TextStyle(color: Colors.white60, fontSize: 12))),
        PrimaryButton(label: running ? c.tr('diag_running') : c.tr('run_test'), icon: Icons.play_arrow, busy: running, onPressed: _run),
        if (!running && rows.isNotEmpty) ...[
          const SizedBox(height: 10),
          OutlinedButton.icon(icon: const Icon(Icons.copy), label: Text(c.tr('copy_report')), onPressed: () { Clipboard.setData(ClipboardData(text: _text())); snack(c, c.tr('report_copied')); }),
          if (!widget.signedOut) ...[const SizedBox(height: 8), OutlinedButton.icon(icon: const Icon(Icons.cloud_upload_outlined), label: Text(c.tr('send_report')), onPressed: _send)],
        ],
        if (!widget.signedOut) Card(color: navy2, margin: const EdgeInsets.only(top: 24), child: Padding(padding: const EdgeInsets.all(14), child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          Text(c.tr('diag_testcall'), style: Theme.of(c).textTheme.titleSmall), const SizedBox(height: 6),
          Text(c.tr('diag_testcall_hint'), style: const TextStyle(fontSize: 12, color: Colors.white60)), const SizedBox(height: 10),
          TextField(controller: testUser, textDirection: TextDirection.ltr, autocorrect: false, decoration: InputDecoration(prefixText: '@', hintText: c.tr('diag_testcall_user'))), const SizedBox(height: 10),
          PrimaryButton(label: c.tr('diag_testcall_start'), icon: Icons.network_check, onPressed: () { final u = testUser.text.trim(); if (u.isNotEmpty) CallController.I.dialTest(u, '', null); }),
        ]))),
        ListenableBuilder(listenable: CallController.I, builder: (_, __) {
          final s = CallController.I.stats;
          if (CallController.I.phase != CallPhase.active || s.isEmpty) return const SizedBox.shrink();
          String f(double v, String u) => v < 0 ? '—' : '${v.toStringAsFixed(v < 10 ? 1 : 0)} $u';
          return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            Padding(padding: const EdgeInsets.only(top: 24, bottom: 4), child: Text(c.tr('live_stats'), style: Theme.of(c).textTheme.titleSmall)),
            ListTile(title: Text(c.tr('rtt')), trailing: Text(f(s['rtt'] ?? -1, 'ms'))), ListTile(title: Text(c.tr('loss')), trailing: Text(f(s['loss'] ?? -1, '%'))),
            ListTile(title: Text(c.tr('bitrate')), trailing: Text(f(s['bitrate'] ?? -1, 'kbps')))]);
        }),
      ])));
}
