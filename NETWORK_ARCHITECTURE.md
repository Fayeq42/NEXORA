# NETWORK_ARCHITECTURE.md (V4)

```
                      ┌────────────── Google (optional per step) ──────────────┐
 Phone ── sign-in ──► │ accounts.google.com / Play services   (only to sign in) │
 Phone ◄── FCM push ─ │ mtalk.google.com …                     (wake closed app)│
                      └──────────────────────────────┬─────────────────────────┘
                                                     │ ID-token keys (cached 1 h, stale ≤ 24 h)
 Phone ──HTTPS/WSS (api, api2 …)──► nginx :443 ──SNI──► FastAPI (single instance) ─► PostgreSQL, Redis
   │                                        └─SNI turn.*─► coturn :5349 (TLS)          │
   │  ◄── HMS / UnifiedPush (optional) ─────────────────────── push dispatcher ◄──────┘
   └──── media: direct UDP, or TURN over UDP 3478 / TCP 3478 / TLS 5349 / TLS 443 (DTLS-SRTP inside)
```

## Paths, in the order ICE/the app tries them
1. **Direct** peer-to-peer (host/server-reflexive candidates, continual gathering) → 2. **TURN/UDP** → 3. **TURN/TCP** → 4. **TURN/TLS** (5349, and 443 via SNI sharing) → 5. relay-only policy forced automatically after a failure, or by the user setting. Network switch or `disconnected` ⇒ ICE restart + renegotiation over the signaling socket.

## Control plane
* **Endpoints**: compile-time `API_BASES` + server-provided (`/network/config`, https/wss only). REST fails over endpoint-by-endpoint on network errors only (never on HTTP errors). WebSocket rotates signaling URLs on handshake failure, reconnects with exponential backoff + jitter, refreshes tokens first, and syncs call state after reconnecting.
* **Session**: NEXORA tokens are independent of Google after sign-in; outages never invalidate them (AUTH_DEPENDENCY_REPORT.md).
* **Wake-up**: parallel providers (FCM, HMS, UnifiedPush) + WebSocket; phone de-duplicates; server prunes dead tokens and fails fast only when all providers definitively fail (PUSH_PROVIDER_COMPATIBILITY.md).
* **Call state machine (server)**: `ringing → answered → ended` or `missed | rejected | busy`; 45 s ring timeout; 15 s reconnect grace; `call.sync` for reconciliation; per-user invite rate limit; blocked/contacts-only enforced server-side.

## Observability
Layered diagnostics in the app (DNS/TCP/TLS/HTTP, WSS upgrade, STUN/TURN per transport, IPv4/IPv6, candidate types, push round-trip, **two-device test session**), `tools/reachability.py` for anyone with Python, `python -m app.healthcheck` for servers, `/readyz`, `/metrics`, JSON logs without query strings.

## Known limits
Single backend instance (state in memory; extra hostnames/IPs are fine, replicas are not). The relay and the signaling server are trusted intermediaries: DTLS-SRTP protects media in transit, **there is no end-to-end encryption**, and operators can see that devices talk to your IPs/domains (SNI is visible). No traffic obfuscation is implemented or claimed.
