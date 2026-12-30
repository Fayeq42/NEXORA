# IRAN_CONNECTIVITY.md

NEXORA is built to give calls the best *legitimate* chance of connecting on restrictive, filtered or unstable networks, using standard protocols only. **It does not guarantee connectivity in Iran or anywhere else, it does not hide traffic from network operators, and it has not been tested on any Iranian network.** Everything below is design intent plus a test plan, not a result.

> **V4 update.** Published reports describe Iran's 2026 internet as tiered/whitelist-based and variable per operator and user, so reachability of *any* foreign host (Google **and** your servers) can differ per network and per day. Read AUTH_DEPENDENCY_REPORT.md (Google dependency and session survival), PUSH_PROVIDER_COMPATIBILITY.md (FCM alternatives and their limits), NETWORK_ARCHITECTURE.md and IRAN_CONNECTIVITY_TESTING_GUIDE.md (the procedure to replace these statements with evidence).

## 1. The biggest limits come before WebRTC
Check these first, because they can make a VPN-free experience impossible regardless of how good the call stack is:

| Dependency | Why it matters | What NEXORA does | Remaining risk |
|---|---|---|---|
| **Google Sign-In** (the only login method, by requirement) | The phone must reach Google's authentication servers to sign in and get an ID token. | Nothing can replace it without adding another login method, which this project deliberately does not have. V4: an existing session survives outages (refresh talks only to your servers; an outage never logs the user out), the server tolerates brief Google outages, and failures are explained with staged evidence. | If Google sign-in is unreachable for a user, they cannot create an account without outside help. **This is the single most likely blocker. Verify it first on a real Iranian network.** |
| **Firebase Cloud Messaging** (wakes a closed/locked phone) | FCM uses Google servers and long-lived connections to them. | V4: optional parallel providers (Huawei Push Kit, UnifiedPush; overlays, uncompiled), push round-trip test, staged FCM reachability rows. Calls ring while the app is open over your own WSS signaling. | If FCM is blocked or throttled, calls to a closed app will not ring unless another provider works on that phone. A self-hosted keep-alive connection is **not implemented**. |
| Google Play Services / Play Store | FCM and Google Sign-In need Play Services; Play Store may be unavailable. | App can be distributed as an APK. | Devices without Play Services cannot sign in or receive pushes. |
| Reachability of **your** domains/IPs | Operators can block or throttle specific IPs, domains or ports. | Multiple API/signaling endpoints with automatic failover (see §3). | You must operate more than one domain/IP and monitor them. |

## 2. Supported connection paths
| Path | Port / transport | When it is used | Notes |
|---|---|---|---|
| Direct peer-to-peer (host / server-reflexive candidates) | UDP (and ICE-TCP if offered) | Whenever both phones can reach each other; found via STUN | Lowest delay and no relay bandwidth; most likely to fail on strict NAT/filtering |
| TURN relay over UDP | 3478/udp | Direct path fails, UDP allowed | |
| TURN relay over TCP | 3478/tcp | UDP blocked or throttled | Head-of-line blocking adds delay |
| TURN relay over TLS | 5349/tcp | Plain TCP or UDP filtered | Looks like ordinary TLS to a port-based filter; still visible as TLS to the operator |
| TURN relay over TLS on **443** | 443/tcp, shared with the HTTPS site by SNI routing in nginx (`infrastructure/nginx/nginx.conf`) | Networks that allow only web ports | Standard `ssl_preread` port sharing, not camouflage: the SNI hostname and IPs remain visible |
| IPv4 and IPv6 | Both, where the network and your servers provide them (publish AAAA records and listen on IPv6 to benefit) | Chosen by ICE | Diagnostics test IPv6 separately |
| Signaling | WSS on 443, multiple hostnames; HTTPS REST with the same failover list | Always | Alternative endpoints come from compile-time `API_BASES` and `GET /network/config` (https/wss only) |

Automatic behaviour in the app: gather all candidate types and keep gathering (`continual gathering`), switch to relay-only policy and restart ICE after a connection failure, ICE restart after network changes or `disconnected`, WebSocket reconnect with exponential backoff and jitter, endpoint rotation on handshake/network failure, audio prioritised over video (video bitrate/resolution/fps stepped down, then video paused), Opus tuned for weak links (FEC, DTX, 32 kbit/s cap). An optional *Always use relay* setting forces relay candidates.

## 3. What NEXORA deliberately does not do
No traffic obfuscation, protocol impersonation, domain fronting, tunnelling through third-party infrastructure, or any technique meant to evade lawful network controls. TLS protects content from passive observers; it does **not** make the traffic invisible: operators can see that a device talks to your IPs/domains, the SNI name, volume and timing. WebRTC media is encrypted with DTLS-SRTP hop by hop; the TURN relay and signaling server are trusted intermediaries. **There is no end-to-end encryption.**

## 4. Server infrastructure required
* 2+ servers or at least 2 public IPs and 2+ domains you control (spares matter more than capacity), ideally in different networks/regions; choose locations by measuring (healthcheck from several vantage points), not by assumption.
* coturn with UDP+TCP 3478, TLS 5349, and TLS 443 via nginx SNI; relay port range open on UDP; `use-auth-secret` with short-lived credentials (TTL 1 h).
* nginx (WSS + HTTPS), FastAPI, PostgreSQL, Redis, valid certificates (Let's Encrypt is free), Firebase project and service account.
* Details and costs: DEPLOYMENT_GUIDE.md. Monitoring: NETWORK_DIAGNOSTICS.md.
* The signaling hub is single-process: all endpoints/hostnames must lead to the **same** backend instance (extra domains/ports/CDN paths are fine; extra backend replicas are not yet supported).

## 5. Safety and legal note for operators and testers
Laws and risks differ by country, and using or testing communication tools can carry legal or personal risk for people in Iran, Afghanistan or elsewhere. Test only with informed, consenting participants who understand the risks. NEXORA is not an anonymity or circumvention tool and must not be described to users as one.

## 6. How to test on real Iranian networks
Use TWO_DEVICE_TESTING.md §4 for the full procedure and results template. Summary:
1. Prepare: build one APK (same build everywhere), set `API_BASES`, have the server healthchecks running from outside the country.
2. On each test phone/network, in this order: **Google sign-in works?** → app *Network diagnostics* → *Test call alerts* (FCM) → voice call → video call → network switch (Wi-Fi↔mobile) → 30-minute call.
3. Use at least: two Iranian mobile operators, two Iranian fixed/Wi-Fi providers, and partners in Afghanistan and Germany on both mobile and Wi-Fi. Repeat at different times of day: restrictions and quality vary.
4. For every run record: operator, network type, time, diagnostics report (copy/paste), which candidate types appeared, whether the call connected, time to connect, perceived audio/video quality, and failures. Send reports from the app (Diagnostics → *Send report*) so the server logs them without personal data.
5. Do not publish a "works in Iran" claim unless the table shows it for the specific networks and dates tested.
