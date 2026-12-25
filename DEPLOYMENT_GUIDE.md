# DEPLOYMENT_GUIDE.md

Nothing here has been executed end-to-end yet (no Docker/Flutter in the build environment). Treat as a checked-by-reading procedure and expect to adjust.

## 1. Free development (no paid services)
| Need | Free option | Limits |
|---|---|---|
| Backend + Postgres + Redis | `docker compose -f docker-compose.dev.yml up --build` (http://localhost:8000, Swagger at `/docs`) | No TLS, no TURN |
| Run API tests | `cd backend && pip install -r requirements.txt && pytest -v`; stdlib tests: `python -m unittest tests.test_stun` | Tests use SQLite and fakes |
| Google sign-in | Google Cloud OAuth clients (free) | Consent-screen verification for public release |
| Push | Firebase project (free Spark tier covers FCM) | - |
| TURN for tests | Run coturn on a spare machine, or use STUN only on one LAN | Public free TURN is unreliable and must not be trusted with real users |
| Android builds | Flutter SDK, Android Studio, `flutter build apk` with a local debug key | - |
Dev app flags: `--dart-define=API_BASE=http://10.0.2.2:8000 --dart-define=ALLOW_CLEARTEXT=true` (emulator → host; never ship ALLOW_CLEARTEXT).

## 2. What costs money in production
* **VPS(es)** with public IPv4 (and IPv6): small instances are enough for signaling; TURN needs bandwidth. Minimum two in different networks/providers if you want resilience.
* **Domains** (≥2) and DNS. **TLS certificates**: Let's Encrypt is free.
* **TURN/relay bandwidth - the dominant cost.** Rough planning numbers (verify against your own measurements): relayed voice ≈ 40 kbit/s per direction ≈ 18 MB/hour/direction; relayed video 500 kbit/s–1.5 Mbit/s ≈ 225–675 MB/hour/direction. A relayed call uses the server's inbound **and** outbound traffic for both directions, so outbound ≈ both directions combined. Many providers bill only outbound traffic or cap monthly transfer; check each provider's current terms and prices. Cap abuse with `max-bps`, `user-quota`, `total-quota` in `turnserver.conf` and the per-user invite limit.
* Optional: managed Postgres/Redis, monitoring, backups, Play Console developer fee (one-time) for Play Store distribution.

## 3. Production procedure
1. **DNS**: `api.example.com` (A/AAAA), `turn.example.com` (A/AAAA), plus a second domain/IP for failover (`api2.example.net`).
2. **Firewall**: 80/tcp, 443/tcp, 3478/udp+tcp, 5349/tcp, relay UDP `49160-49999`. Keep 8000, 5432, 6379 closed to the internet.
3. **Certificates**: `certbot certonly --webroot -w ./certbot-www -d api.example.com -d turn.example.com ...`; copy/link `fullchain.pem` and `privkey.pem` into `infrastructure/nginx/certs/` (also mounted for coturn). Renew with a cron/systemd timer and reload nginx/coturn.
4. **Secrets**: `cp .env.example .env`; set `POSTGRES_PASSWORD`, `JWT_SECRET` (`openssl rand -hex 48`), `TURN_SECRET` (same value as `static-auth-secret` in `turnserver.conf`), `GOOGLE_CLIENT_ID`, `PUBLIC_BASE_URL`, `API_ENDPOINTS`, `SIGNALING_ENDPOINTS`, `TURN_URLS` (list UDP, TCP, TLS 443 and TLS 5349 variants), `METRICS_TOKEN`. Put the Firebase service-account JSON at `./secrets/firebase-service-account.json`. Never commit these.
5. **Config files**: edit `infrastructure/coturn/turnserver.conf` (`external-ip`, `realm`, secret, cert paths) and `infrastructure/nginx/nginx.conf` (`server_name`, SNI map for `turn.example.com`).
6. **Start**: `docker compose up -d --build`. The backend container runs `alembic upgrade head` on start. Check `curl https://api.example.com/readyz`.
7. **Verify infrastructure from outside**: `python -m app.healthcheck ...` (see NETWORK_DIAGNOSTICS.md). All UDP/TCP/TLS bindings and allocations should pass before involving testers.
8. **Firebase and Google OAuth**: docs/firebase.md and docs/google_auth.md (package `com.nexora.nexora`; SHA-1 of your *release* key in both Firebase and the Android OAuth client; Web client ID in backend `GOOGLE_CLIENT_ID` and `GOOGLE_WEB_CLIENT_ID` dart-define).
9. **Build the app**: `./tools/apply_android_overlay.sh`, add `google-services.json`, then `flutter build apk --release --dart-define=API_BASES=https://api.example.com,https://api2.example.net --dart-define=GOOGLE_WEB_CLIENT_ID=...` (create a release keystore first; not provided).
10. **Operate**: scheduled healthchecks, scrape `/metrics`, back up Postgres, rotate `TURN_SECRET`/`JWT_SECRET` with a plan (rotation logs everyone out/invalidates credentials), purge expired `sessions` rows periodically (not automated yet).

## 3b. Optional push providers (V4)
* FCM: service-account JSON (`FIREBASE_CREDENTIALS_FILE`). * Huawei: `HMS_APP_ID`, `HMS_CLIENT_ID`, `HMS_CLIENT_SECRET` (needs a Huawei developer project; availability for your region unverified). * UnifiedPush: nothing to configure; optionally `UNIFIEDPUSH_ALLOWED_HOSTS=ntfy.example.org` to accept only your own push server. Client overlays for HMS/UnifiedPush are unbuilt: see PUSH_PROVIDER_COMPATIBILITY.md.
* Run `alembic upgrade head` (migration 0002 adds `devices.provider` and `devices.created_at`; existing rows become `fcm`).
* Reachability from your operators' vantage points: `tools/reachability.py --nexora https://api.example.com --nexora https://api2.example.net`.

## 3c. E-mail sign-in in production (V5)
* Set `ENVIRONMENT=production`: the API **refuses to start** with a weak `JWT_SECRET`, non-https `PUBLIC_BASE_URL`, SQLite, console/memory mail, plaintext SMTP, `ALLOW_WS_QUERY_TOKEN=true`, disabled rate limiting or a well-known `METRICS_TOKEN`.
* SMTP: `EMAIL_BACKEND=smtp`, `SMTP_HOST/PORT/USER/PASSWORD`, `SMTP_TLS=starttls|ssl`, `MAIL_FROM`. Use a transactional mail provider or your own MTA; publish **SPF, DKIM and DMARC** for the sending domain, and monitor bounces. Check with `python3 tools/smtp_check.py --host … --send-to you@…`.
* Links in e-mails use `PUBLIC_BASE_URL`; they must be reachable from users' browsers (or users paste the token in the app).
* Cron/systemd timer: `python -m app.maintenance` daily.
* Argon2 uses ~64 MiB per hash (4 concurrent at most): size the container accordingly or tune `ARGON2_*`.
* Cost note: SMTP relays have free tiers with daily limits; production volumes and dedicated IPs may cost money. Whether mail reaches users in Iran/Afghanistan is untested.

## 4. Scaling and failure limits
Signaling state (connections, ringing calls, busy flags, timers) lives in one backend process. Run exactly one backend instance; extra hostnames/IPs pointing at it are fine. Running replicas needs Redis pub/sub/shared call state (not implemented). coturn can be scaled out independently by adding more TURN URLs.
