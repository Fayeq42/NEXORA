# Changelog

## V5 (0.5.0) - e-mail sign-in, account linking, hardened sessions, build tooling, release audit
Status: **written, not compiled; only the dependency-free tests were executed (57 pass)**: see BUILD_STATUS.md. Google Sign-In and all V4 features are preserved; existing routes keep their paths and fields.

### Authentication (AUTH_DEPENDENCY_REPORT.md §8-10)
- **Optional e-mail + password**: register → verification link/token (24 h, single use) → sign in; unverified addresses never sign in. Argon2id (`argon2-cffi`), NFKC, 10-128 chars, common-password/e-mail/name checks, bounded concurrent hashing, dummy-hash timing parity.
- **Recovery**: forgot (uniform 202) → 30-min single-use link/token → reset ends all sessions and notifies the mailbox; change password (re-issues this device's session). Web pages for the e-mail links are no-JS, POST-confirmed (link scanners cannot consume tokens), CSP-locked, Persian/Dari/English.
- **Brute-force protection**: per-IP and per-account throttles (Redis when configured), per-address mail caps, no permanent lock-out.
- **Account linking** (re-authentication required; never by e-mail equality; never merges two accounts): Google→e-mail, e-mail→Google, unlink; all data stays on the same user row.
- **Sessions**: access tokens bound to a session family (immediate logout/revocation, sockets closed), refresh families (reuse revokes only that login), `GET /auth/sessions`, revoke one device, logout everywhere, **single-use WebSocket tickets** instead of tokens in URLs.
- **Outage behaviour kept and tightened**: single-flight refresh on the client; only an explicit 401 ends a session; cached profile; connection banner.
- New tables `password_credentials`, `email_tokens`; `sessions` gains family/created/last-used/label (migration 0003, backwards compatible).

### App
E-mail sign-in/create-account, check-your-email (resend with cooldown, paste token), forgot/reset, **Sign-in methods** screen (link/unlink, change password, devices, test e-mail), existing-account hint after Google sign-up; 58 new strings (en/fa/prs).

### Build preparation (BUILD_GUIDE.md)
`scripts/` for Linux/macOS/WSL (bash) and Windows (PowerShell): environment check, Flutter deps/analyze/test, Android debug/release APK (+checksum), backend tests (stdlib-only mode), migrations (upgrade/downgrade/check/status), full pipeline. `tools/patch_gradle.py` (idempotent; Kotlin DSL, Groovy and legacy templates; minSdk 26, Firebase dependency, conditional google-services) with fixture tests. `analysis_options.yaml`, pinned requirement ranges, `requirements-dev.txt`, troubleshooting table, release-signing steps.

### Release security audit (SECURITY_AUDIT.md)
11 findings fixed (immediate token revocation, tokens out of URLs, refresh-replay race, validation-error reflection, **e-mail newline bug found by test**, blocked-user visibility, device-registration cap, `/media` CSP, log redaction, production-config guard, SQLite FK parity); area-by-area review; residual risks listed.

### Operations
`python -m app.maintenance` (purge tokens/sessions/abandoned registrations), `tools/smtp_check.py` (staged SMTP check), `tools/reachability.py --mail` (mailbox provider reachability), `ENVIRONMENT=production` startup guard, SMTP/Argon2 settings in `.env.example`.

### Documents updated
AUTH_DEPENDENCY_REPORT (e-mail method, linking, separate e-mail dependency), PUSH_PROVIDER_COMPATIBILITY (availability table, token handling, support tree), IRAN_CONNECTIVITY_TESTING_GUIDE (sign-in/e-mail/session tests), BUILD_STATUS, DEPLOYMENT_GUIDE, LOCALIZATION_REVIEW.

### Remaining
Run the full pytest/Flutter/Gradle pipeline and fix what breaks; native Persian/Dari review; SPF/DKIM/DMARC and real mail tests; all real-device and Iranian-network testing; passkeys/2FA and e-mail change (need your decision); multi-instance state.

## V4 (0.4.0) - Google-independence audit, push providers, honest diagnostics
Status: **written, not compiled; only the stdlib backend tests were executed (30 pass)**: see BUILD_STATUS.md. V3 features are preserved; existing API routes keep their paths and fields.

### Authentication availability (AUTH_DEPENDENCY_REPORT.md)
- **An outage can never log a user out**: refresh is tri-state (ok / rejected / unreachable); only an explicit 401 from NEXORA ends a session; offline start keeps the session and shows the cached profile; the sign-in screen explains an expired session.
- **Sign-in failures are explained, not endless**: 60 s cancellable wait, classified messages (Google unreachable / config error / NEXORA unreachable / server cannot reach Google / rejected), then staged DNS→TCP→TLS→HTTP probes of Google and NEXORA to say which side is down.
- **Server**: `google_verify` caches Google signing keys (1 h, stale up to 24 h), distinguishes "Google unreachable" (`503 google_unavailable`, Retry-After) from "invalid token" (401); no validation is skipped. Google Sign-In itself unchanged and still the only login.

### Push independence (PUSH_PROVIDER_COMPATIBILITY.md)
- Provider abstraction on server and phone: **FCM, Huawei Push Kit, UnifiedPush**; `devices.provider` + `created_at` (migration 0002, defaults to `fcm`); `/devices` accepts `provider`; `GET /devices`; `POST /devices/test-push` tests every registered provider.
- UnifiedPush endpoints: strict SSRF guard (https, public IPs only, pinned connection, no redirects, size/time caps, optional allow-list).
- Phone: native `onPush` shared by all providers; provider detection (`pushCapabilities`); user setting *Automatic / FCM / Huawei / UnifiedPush*. Huawei and UnifiedPush Android clients are **optional overlays, uncompiled**.

### Incoming calls (backend)
- Fan-out with per-device results; dead/expired tokens pruned; call fails fast as "offline" only if every provider definitively failed (an unconfigured provider counts as unknown); `call.progress` tells the caller whether the callee was reached by socket and how many pushes were accepted.
- Late/duplicate/reordered pushes: `sent_at`/`expires_at`/TTL, cancelled-call memory, de-duplication by `call_id`, single missed-call notification.
- Reconnect: `call.sync` (on connect and on request) reconciles call state; pending invites are redelivered.

### Diagnostics (NETWORK_DIAGNOSTICS.md)
Staged (DNS/TCP/TLS/HTTP) checks for API endpoints (IPv4 and IPv6), Google sign-in and key endpoints, FCM connection hosts (labelled connect-only), real WebSocket upgrade per signaling endpoint, STUN/TURN per transport, registered push providers, real push round trip, and a **two-device test-call session** (signaling + ICE/TURN + DTLS data channel; reports path, setup time, RTT, loss). Signed-out mode for the sign-in screen. `tools/reachability.py` offers the same staged logic to testers without the app.

### Documents
AUTH_DEPENDENCY_REPORT, PUSH_PROVIDER_COMPATIBILITY, NETWORK_ARCHITECTURE, IRAN_CONNECTIVITY_TESTING_GUIDE (new); IRAN_CONNECTIVITY, NETWORK_DIAGNOSTICS, TWO_DEVICE_TESTING, DEPLOYMENT_GUIDE, BUILD_STATUS updated. 52 new strings in English/Persian/Dari (Dari still needs native review).

### Remaining
See BUILD_STATUS.md "Not implemented", above all: no wake-up path exists for phones without a working push provider; Google sign-in alternatives need your decision; nothing is verified on real devices or Iranian networks.

## V3 (0.3.0) - connectivity resilience, diagnostics, Android 14 background rules
Status: **written, not compiled, mostly not executed** (see BUILD_STATUS.md for exactly what ran). V2 features are preserved; no API route was removed or changed incompatibly.

### Connectivity (see IRAN_CONNECTIVITY.md)
- **Endpoint failover**: compile-time `API_BASES` list plus server-provided alternatives (`GET /network/config`, https/wss only). REST calls rotate endpoints on network failure; WebSocket tries the next signaling endpoint; reconnect uses exponential backoff with jitter.
- **ICE**: continual gathering, candidate pool, max-bundle, automatic relay-only fallback after a connection failure, optional *Always use relay* setting, ICE restart with renegotiation (V2) kept.
- **TURN over UDP/TCP/TLS and TLS on 443** (nginx SNI port sharing), multiple URLs, short-lived credentials (unchanged scheme), denied-peer ranges and quotas in coturn config.
- **Weak networks**: audio-first policy (video bitrate, resolution and frame-rate steps, then video paused with an "audio only" notice and automatic resume), Opus FEC/DTX/32 kbit/s tuning, quality indicator (icon + text) in calls.
- **Diagnostics screen rewritten**: per-endpoint latency, per-transport STUN binding and authenticated TURN allocation (UDP/TCP/TLS), IPv6 check, WebRTC candidate types, push-delivery test, advice text, copy/send report.
- **Backend**: `/network/config`, `/network/probe`, `/network/report`, `/readyz`, `/metrics` (token), `/devices/test-push`; JSON logs without query strings; request IDs; per-user invite rate limit; stdlib STUN/TURN client and `app.healthcheck` CLI.

### Android
- `CallForegroundService` (types phoneCall|microphone|camera) started on call start; foreground-service permissions in the manifest (Android 14+).
- Battery-optimization status and settings shortcut with OEM guidance; push test (`push_test` handled natively).

### Quality
- Executed: 8 stdlib tests (STUN/TURN/credentials). Written, not run: ~20 new pytest cases (`test_network.py`), Dart tests for SDP tuning, endpoint failover and the STUN probe.
- Accessibility: button semantics for call controls; quality shown with icon and text, not colour alone.
- Localization: 38 new strings in English, Persian, Dari; review sheet in `docs/LOCALIZATION_REVIEW.md` (not native-reviewed).

### Deployment
- `docker-compose.yml` is production-style (host-network nginx + coturn); `docker-compose.dev.yml` is the zero-cost local stack. New docs: IRAN_CONNECTIVITY, NETWORK_DIAGNOSTICS, DEPLOYMENT_GUIDE, TWO_DEVICE_TESTING, BUILD_STATUS.

### Remaining (see BUILD_STATUS.md "Not implemented")
Self-hosted push alternative, multi-instance signaling, real-time HTTPS fallback, WebSocket ticket auth, native Persian/Dari review, all device/network verification.

## V2 (this release) - phase 2: UI, native calling, hardening
Status: **written, not compiled, not run.** No Flutter, Docker, Kotlin compiler, Redis or Python packages were available; only Python syntax and XML well-formedness were checked.

### Correction to V1 notes
V1 said all 11 requested tables existed. Actually 8 tables exist: profiles live in `users`, notification tokens in `devices`, and call participants are `call_records.caller_id/callee_id` (1:1 calls only). Models are unchanged in V2.

### Backend
- **Alembic**: `0001_initial.py` creates all 8 tables (+ test that compares migration columns to the models).
- **Rate limiting** (`ratelimit.py`): Redis fixed-window when `REDIS_URL` is set, in-memory fallback. Applied to login, refresh, search, profile, avatar, TURN. WebSocket: 64 KB message cap, 40 msgs/s cap.
- **Redis**: added to Docker Compose; used for rate limiting only.
- **Security**: refresh-token reuse detection revokes all sessions of that user; security headers; username search escapes wildcards; payload size/format validation on signaling (SDP size, call-id format); account deletion closes the socket; nginx no longer logs `/ws` URLs (token is in the query string); avatar upload validates magic bytes and size.
- **Signaling**: server-side 45 s ring timeout; pending invites re-delivered when the callee connects after a push wake-up (V1 comment claimed this but it was not implemented); 15 s reconnect grace instead of dropping a call on any socket blip; renegotiation relay for ICE restart; stranger-injection checks; busy/blocked/contacts-only/offline outcomes recorded; stale connection replacement; `last_seen` updates.
- **Push**: FCM sent in addition to WebSocket delivery (native side de-duplicates), call-cancel/missed-call messages, dead-token cleanup, short-lived `action_token` + `POST /calls/{id}/decline` for the native Decline button.
- **New endpoints**: `/healthz`, `GET/PATCH /me/privacy`, `POST /me/avatar`, `GET /users/{username}`, contacts CRUD, `GET/DELETE /blocks`, `DELETE /devices`. `/auth/google` now also returns `is_new`; `/calls/history` now includes `peer` and `duration`. Existing fields and routes are unchanged.
- **Tests**: ~35 pytest cases (auth, uniqueness, refresh rotation, privacy, signaling accept/reject/cancel/busy/blocked/offline/timeout/reconnect/injection, native decline, rate limit, migration).

### Flutter
- All 19 screens: splash, welcome, Google login, account created, username setup, profile (with photo upload), dashboard, search, contacts, user details, incoming, outgoing, voice and video call, call history, settings, privacy (+blocked users), network diagnostics, about.
- `CallController`: one state machine for incoming/outgoing/active/ended, auto-answer from native actions, permission handling, audio-route handling (earpiece/speaker/Bluetooth/wired, auto-switch to Bluetooth), mute, camera on/off/flip.
- `CallService` (V1 API preserved): WebSocket auto-reconnect with backoff and token refresh, ICE candidate buffering (V1 could lose early candidates), ICE restart + renegotiation, live stats, adaptive video bitrate/resolution.
- Network change handling via `connectivity_plus`; missed calls recorded server-side and shown in history; missed-call notifications.
- Diagnostics screen runs real checks: API latency, signaling state, ICE config, STUN and TURN candidate gathering.
- Localization: English, Persian, Dari with RTL (Dari reuses Persian Material/Widgets localizations; Flutter has none for `prs`). **Dari wording needs review by a native speaker.**
- Branding: original logo (Dart painter + SVG), adaptive launcher icon (vector, with themed monochrome layer), notification icon.

### Android native (Kotlin)
FCM service, self-managed Telecom ConnectionService, full-screen incoming-call notification, decline/hang-up receiver, missed-call and ongoing-call notifications, audio routing, lock-screen handling, `tools/apply_android_overlay.sh`.

## Remaining tasks
1. **Compile and run everything**: expect Dart/Kotlin/Gradle fixes. Run `pytest` and `flutter test`.
2. Real-device verification of the matrix in `docs/testing.md`; Android 14 background media rules; OEM FCM behaviour; Bluetooth routing with flutter_webrtc.
3. Signaling hub state is in one process: horizontal scaling needs Redis pub/sub (or sticky sessions) for sockets, busy state and timers.
4. Flutter UI/widget tests and integration tests (only i18n tests exist). No automated test of real WebRTC media.
5. Native-speaker review of Persian and Dari strings; bundle a Persian font (Vazirmatn) if system fallback fonts look poor; Dari-specific Android resources (`values-prs` is not resolved by Android, Dari users see the Persian notification text).
6. Play Store assets (512 px icon from `assets/branding/nexora_logo.svg`, screenshots), release signing, ProGuard/R8 check, privacy policy.
7. Production ops: TLS for coturn, restricting coturn relay ranges, backups, log scrubbing, periodic purge of expired refresh sessions, monitoring.
8. Group calls, in-call chat, E2EE (not provided; the app says so), iOS.
9. Token in WebSocket query string is a known weakness; consider a short-lived ticket endpoint.
