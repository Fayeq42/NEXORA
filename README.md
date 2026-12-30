# NEXORA
Android one-to-one voice/video calling: Flutter + flutter_webrtc, FastAPI signaling, PostgreSQL, coturn.

## STATUS (honest)
Version 0.5.0. See **BUILD_STATUS.md**: 57 dependency-free tests were executed (against local fakes); everything else, including the whole Flutter app, the Kotlin layer, the pytest suite and the PowerShell scripts, is written but **not compiled or run**. No sign-in (Google or e-mail), e-mail delivery, push or call has been tested on real devices or networks, including Iranian, Afghan or German ones. NEXORA cannot guarantee connectivity on restrictive networks, depends on Google for Google sign-in and on the user's mailbox for e-mail sign-in, and has no end-to-end encryption.

Build: **BUILD_GUIDE.md** (Windows, Linux, Android environment) and `scripts/`. Security: **SECURITY_AUDIT.md**. Auth: `AUTH_DEPENDENCY_REPORT.md`. Push: `PUSH_PROVIDER_COMPATIBILITY.md`. Network: `NETWORK_ARCHITECTURE.md`, `IRAN_CONNECTIVITY_TESTING_GUIDE.md`, `NETWORK_DIAGNOSTICS.md`. Ops: `DEPLOYMENT_GUIDE.md`. History: `CHANGELOG.md`.

Quick start: `scripts/backend_test.sh --stdlib-only` (needs only Python) → `scripts/all.sh` (needs Flutter + Android SDK) → `docker compose -f docker-compose.dev.yml up --build`.
