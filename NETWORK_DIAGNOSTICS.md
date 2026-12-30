# NETWORK_DIAGNOSTICS.md

## In the app: Settings → Network diagnostics
Real checks from the phone, on its current network. Nothing is simulated.

| Row | What it does | Pass means | Fail usually means |
|---|---|---|---|
| Network | Reports Wi-Fi / mobile / VPN / none (informational) | - | - |
| Server `<host>` (one per configured API endpoint) | HTTPS `GET /healthz`, latency | That endpoint is reachable and TLS works | DNS/IP/port blocked, endpoint down, bad certificate, captive portal |
| Signaling connection | Current state of the WSS signaling socket | Socket is up | WSS blocked/reset, expired session, server down |
| STUN/TURN configuration | Fetches short-lived ICE servers from the API | At least one TURN entry with credentials | TURN not configured or API unreachable |
| `STUN/TURN udp|tcp|tls://host:port` | STUN Binding request over that exact transport; shows round-trip time and your public (mapped) address | Port reachable over that transport | Port/transport filtered or server down |
| `TURN allocation …` | Authenticated TURN Allocate (and release) with the real credentials | Relay works on that transport; credentials valid | Wrong secret/realm, clock skew (credentials expired), quota, firewall on relay ports |
| IPv6 reachability | Binding request over IPv6 to the first ICE host | IPv6 path to your server works | Informational: no IPv6 on network or server (not a call failure by itself) |
| WebRTC candidates | Gathers candidates in the real WebRTC engine and lists types | `host` (local), `srflx` (STUN worked), `relay` (TURN worked) | Missing `srflx` = STUN blocked; missing `relay` = TURN unreachable from the engine |
| Push notifications | Server sends a test FCM message; app waits 10 s | Push reached this phone | Firebase not configured, Google push endpoints blocked/slow, battery restrictions, no Play Services |

A summary line maps results to advice: relay over UDP OK → good; only TCP/TLS relay OK → UDP filtered but calls should work; no relay → only direct paths can work; server unreachable → no signaling possible.

**Buttons:** *Copy report* (plain text, no credentials/tokens/e-mail) and *Send report to NEXORA* (`POST /network/report`: network type, app version, candidate types and per-check pass/fail + latency only; no IPs are stored by the application).

Limits: results describe this phone at this moment. A pass does not prove a long call will survive throttling; a fail on one transport does not mean calls fail (another path may work).

## V4 additions
| Row | What it does | Notes |
|---|---|---|
| Server `<host>` / IPv4 / IPv6 | **Staged** DNS → TCP → TLS → HTTP `GET /healthz`; the row shows which stage broke | Replaces the single-number V3 check. A TCP connect alone is never shown as a pass |
| Google sign-in endpoint / key endpoint | Same staged check against Google's OpenID discovery document and certificate endpoint | Approximates what Google Play services needs; Play services may use other hosts, so only a real sign-in is proof |
| Firebase push connection | Staged DNS → TCP → TLS to `mtalk.google.com` on 5228 and 443, plus HTTPS to `fcm.googleapis.com` | "Connect only": does not prove push delivery (see Push notifications row) |
| Signaling (WebSocket) | Real WSS upgrade with your token against every signaling endpoint | Proves the 101 handshake, not a long-lived socket |
| Push providers | Registered providers and status (FCM/HMS/UnifiedPush) | `not configured in this build` / `not available` / `failed` / `registered` |
| Push notifications | Real push round trip (10 s) | The only valid evidence that alerts reach the phone on this network |
| **Test call setup with another device** | Real signaling + ICE/TURN + DTLS data session with a second phone (consent required on their side); shows setup time, selected path (direct/relay + transport) and RTT/loss over 20 probes | Uses no microphone/camera; make a normal call to test audio. Both phones show a result |

Signed-out mode (opened from the sign-in screen) runs only the checks that need no account (server, Google, FCM-connect rows).

Command-line equivalent for anyone with Python: `tools/reachability.py` (same staged logic, IPv4/IPv6, JSON output) and `python -m app.healthcheck` for the server side.

## During a call
Signal-strength icon (good/fair/poor from packet loss and round-trip time, with text for accessibility), "Reconnecting…" when ICE is disconnected, and an "audio only" notice when video was paused to protect voice. Live loss / RTT / bitrate appear in Diagnostics while a call is active.

## On the server (monitoring)
* `python -m app.healthcheck --api https://api.example.com --wss wss://api.example.com/ws --ice "<urls>" --turn-secret "$TURN_SECRET" [--ws-token T] [--family 4|6]` → JSON per check, exit code 1 on any failure. Binding checks on UDP/TCP/TLS and an authenticated TURN allocation per URL. Run it from several networks (inside the target country if you have a legitimate vantage point) on a schedule and alert on failures.
* `GET /healthz` (process up), `GET /readyz` (DB, Redis status; 503 if DB down).
* `GET /metrics` (Prometheus text, enabled by `METRICS_TOKEN`, bearer auth): `nexora_calls_total{outcome}`, `nexora_ws_connections_total`, `nexora_ws_active`, `nexora_calls_active`, `nexora_push_total{result}`, `nexora_rate_limited_total{route}`, `nexora_http_requests_total{status}`, `nexora_diag_checks_total{check,ok}` (from client reports).
* JSON logs on stdout (`event` records: `http`, `ws_connect`, `diag_report`). Query strings are never logged (WebSocket tokens travel in the query), and uvicorn access logs are disabled.
* coturn logs to stdout; watch for 401/403 spikes (credential expiry, clock drift) and allocation quota errors.

## Reading `diag_report` logs
Group by `network` and by failing `check` key (`binding_udp_3478`, `alloc_tls_443`, `ipv6`, `push`, `gather`, `api_1`). A pattern of `binding_udp_*` false with `alloc_tls_443` true on one network type is the signature of UDP filtering; `api_*` false across all reports from a region points at your domains/IPs being blocked or throttled.
