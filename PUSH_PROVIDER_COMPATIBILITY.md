# PUSH_PROVIDER_COMPATIBILITY.md (V4)

A push provider only **transports a small data message to a phone that the operating system lets it reach**. It cannot make a phone ring if (a) the provider's servers or the phone's persistent connection to them are blocked, (b) the OS or phone maker kills/freezes the app or the provider's service, or (c) no provider is installed. No self-hosted server can wake an arbitrary Android phone by itself: without Google Play services, Huawei Mobile Services, or a distributor app that keeps a connection open, Android gives a closed app no way to be woken. NEXORA does not claim otherwise.

## 1. Providers
| Provider | Status in V4 | Needs on the phone | Needs on the server | Main failure modes |
|---|---|---|---|---|
| **FCM** (default) | Implemented client + server (V1–V3), now behind the provider abstraction | Google Play services, Firebase config (`google-services.json`) | Service-account JSON | Google push endpoints unreachable/throttled on the network (reported for Iran in 2022, current status unknown); no Play services; OEM battery management |
| **Huawei Push Kit (HMS)** | Server client implemented and tested against a local fake; Android client = **optional overlay, uncompiled** | Huawei device with HMS Core, `agconnect-services.json` | `HMS_APP_ID/CLIENT_ID/CLIENT_SECRET` | Huawei developer-account availability for your region (**not verified**); Huawei documents that high-urgency data messages may need a special permission, otherwise delivery can be delayed; HMS endpoints may be unreachable |
| **UnifiedPush** | Server delivery implemented and tested against a local fake (incl. SSRF guard); Android client = **optional overlay, uncompiled** | A distributor app (e.g. ntfy) | Optional host allow-list | The distributor's own server must be reachable from phone and NEXORA server; public instances may be blocked where you need them; distributor battery exemptions |
| **App-open WebSocket** | Implemented (V1+) | App running | – | Android suspends background apps: not a wake-up mechanism |
| Self-hosted "keep-alive" service (foreground service + own socket) | **Not implemented.** It would need a persistent notification, battery exemptions and Play-policy review, and still gets killed by some OEMs | – | – | – |

## 2. How the app chooses
Settings → *Notification provider*: **Automatic** registers *every* provider that is available on the phone (FCM if Firebase is configured and Play services exist; HMS if the overlay and an app id are present; UnifiedPush if a distributor app is installed), or the user can pick exactly one. The server fans out to all registered devices of the callee; the phone de-duplicates by `call_id`. Detection is done natively (`pushCapabilities`); results appear in Settings and Diagnostics. "Test call alerts" sends a real push and waits for it to arrive, so users learn *on their own network* whether alerts work.

## 3. Incoming-call correctness (backend + phone)
| Situation | Behaviour |
|---|---|
| Callee online (WebSocket) | Invite delivered immediately; push is also sent (phone ignores it while the UI is in the foreground) |
| Callee offline, ≥1 device registered | Push dispatched; caller gets `call.progress {ws:false, pushed:n}` ("trying to reach…") |
| Callee has no device and no socket | Fails fast: "offline" (recorded as missed) |
| Every provider reports the token dead/failed | Fails fast as "offline"; dead tokens are deleted. A provider that is **not configured** counts as *unknown*, so the call keeps ringing instead of failing |
| Expired token | FCM `Unregistered`/`SenderIdMismatch`, HMS `80300007`, UnifiedPush `404/410` → registration removed; the app re-registers on next start |
| Push arrives late | Payload carries `sent_at`/`expires_at` (45 s window); phone drops it (and shows a single missed-call entry) if expired, unless its clock is implausible (>10 min off), in which case it relies on the server's cancel push; providers also get a 45 s TTL |
| Cancel arrives before invite (reordering) | Phone remembers cancelled `call_id`s for 10 min and never rings for them |
| Duplicate delivery (WebSocket + push, or two providers) | De-duplicated by `call_id` (notification id and Telecom connection) |
| Caller hangs up / 45 s timeout | `call_cancel` push with `missed=1` → one missed-call notification; history shows "missed" |
| Callee reconnects after a network drop | Pending invites are re-sent; `call.sync` tells both sides the server's view (answered/ended/…); a call survives a 15 s signaling gap |
| Callee has two phones | Both ring; the first to answer wins, the other receives the end event |

## 4. Android restrictions you cannot design around
Doze/App Standby, vendor task killers (Xiaomi, Huawei, Oppo/OnePlus, Vivo, Samsung, others), notification permission (Android 13+), full-screen intent approval (Android 14+), background-activity-start limits, foreground-service type rules, Play Store policies on battery-exemption requests (the app only opens the system list; it does not request the exemption permission). Users in the target regions often run vendor builds with aggressive killers: expect "closed app" delivery to be unreliable on some devices whatever the provider.

## 5. Privacy and security of push
* The push payload contains: `call_id`, call kind, caller username and display name, timestamps, a 90-second action token and the decline URL. **The push provider (Google, Huawei, or your UnifiedPush server) can see this metadata.** No SDP, media, tokens with long life, or e-mail addresses are sent. Reducing this to an opaque ID (fetch details over the socket after wake-up) is possible future work.
* UnifiedPush endpoints are client-supplied URLs the server will POST to. Guards: https only, port 443 or ≥1024, resolves only to **public** IPs (loopback, RFC1918, link-local, CGNAT, multicast rejected), connection pinned to the validated IP (anti DNS-rebinding), redirects not followed, 4 KB response cap, 5 s timeout, optional host allow-list, endpoints failing the guard are deleted.
* HMS and FCM credentials live only on the server.

## 6. Configuration
Backend: `FIREBASE_CREDENTIALS_FILE`, `HMS_APP_ID`, `HMS_CLIENT_ID`, `HMS_CLIENT_SECRET`, `UNIFIEDPUSH_ALLOWED_HOSTS`, `PUBLIC_BASE_URL`. App: `google-services.json`; `--dart-define=HMS_APP_ID=…` and `tools/apply_android_overlay.sh --with-hms`; `--with-unifiedpush` (see `android_app/android_overlay_optional/*/README.md`; both overlays are **unbuilt**). Metrics: `nexora_push_total{provider,result}`.

## 7. Verification status
Executed here: UnifiedPush and HMS server clients against local fake servers (status mapping, headers, token caching/refresh, SSRF refusals, redirects not followed), dispatcher semantics (undeliverable vs unknown, payload stamping). Written, not run: pytest call-flow tests (progress, dead-token pruning, one-provider-enough, cancel push), all Kotlin. **No real FCM/HMS/UnifiedPush message has ever been delivered by this code.**

Sources: Firebase "Configure your network for FCM" <https://firebase.google.com/docs/cloud-messaging/network-configuration> (hosts/ports FCM needs; consult for the current list), Huawei Push Kit server API <https://developer.huawei.com/consumer/en/doc/HMSCore-References/https-send-api-0000001050986197/>, UnifiedPush overview <https://f-droid.org/cs/2022/12/18/unifiedpush.html>, Digiato 2022 report (see AUTH_DEPENDENCY_REPORT.md §4).

## 8. V5 updates
* **Providers unchanged**: FCM (implemented), Huawei Push Kit and UnifiedPush (server side tested against local fakes, Android clients are uncompiled optional overlays). Nothing in V5 changes what a closed phone with **no working provider** can do: **it will not ring**, and NEXORA does not promise otherwise. Users in that situation get alerts only while the app is open (and an honest notice in Settings).
* **Availability summary (what must be true for a closed phone to ring)**
| Provider | Requires on the phone | Requires on the network | Requires on the server | Unknowns |
|---|---|---|---|---|
| FCM | Google Play services + Firebase config in the build | Google push hosts reachable (see Firebase network documentation) | service-account JSON | reachability in Iran is unmeasured; reported restrictions exist |
| Huawei Push Kit | HMS Core, overlay + `agconnect-services.json` | Huawei push endpoints reachable | `HMS_*` credentials | Huawei account availability by region; high-urgency permission |
| UnifiedPush | a distributor app (e.g. ntfy) and the overlay | distributor's server reachable from phone **and** NEXORA server | optional host allow-list | which distributor works on which network |
| none | | | | **no incoming calls while the app is closed** |
* **Token handling audit (V5)**: tokens are never returned by the API or logged; max 10 devices per user; logout deletes this phone's token; dead tokens are pruned; UnifiedPush endpoints are SSRF-checked on registration **and** at send time; ownership of a token moves if another account registers it (requires knowing the token).
* **Push does not authenticate anything**: sign-in, sessions and WebSocket authorization never depend on push; the decline action token in a push is single-purpose, 90 s, bound to one call and one user.
* **Support decision tree**: (1) *Test call alerts* passes → provider works on this network; (2) fails but WebSocket diagnostics pass → push path blocked or throttled: try another provider/network, check battery settings; (3) all fail → calls ring only while the app is open. Record outcomes per operator/device in IRAN_CONNECTIVITY_TESTING_GUIDE.md.
