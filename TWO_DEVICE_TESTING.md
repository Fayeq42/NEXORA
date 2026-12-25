# TWO_DEVICE_TESTING.md

**No result in this repository has been produced on real devices or real networks. The tables at the end are empty on purpose.**

## 1. Automated tests (run these first; none were run for Flutter/pytest/Kotlin in the build environment)
```
cd backend && pip install -r requirements.txt
pytest -v                          # API, auth, signaling, reconnect/grace, missed calls, rate limits, network endpoints, migration
python -m unittest tests.test_stun # stdlib: STUN/TURN wire format, UDP/TCP/TLS, TURN auth, TURN credentials (executed in V3: 8 tests OK)
cd ../android_app && flutter pub get && flutter test   # i18n parity + RTL, SDP tuning, endpoint failover, STUN probe vs loopback
```
Not automatable here, so manual only: FCM delivery, background/locked-screen behaviour, Android Telecom/foreground service, Bluetooth routing, real network switching and weak-network behaviour.

## 2. Setup
Two Android 8+ phones with Google Play Services, two Google accounts, the same release APK, server up and `healthcheck` green, Firebase configured. Note phone model/Android version/OEM.

## 3. Functional two-device matrix (A calls B unless noted)
| # | Scenario | Expected |
|---|---|---|
| 1 | Sign in both; set usernames; Diagnostics on both | Server/signaling/STUN/TURN rows pass |
| 2 | Foreground voice call; mute; speaker; duration | Two-way audio; controls work |
| 3 | Foreground video; camera off/flip | Video both ways; PIP updates |
| 4 | B backgrounded (Home) | Heads-up/full-screen alert; Answer works |
| 5 | B locked | Screen wakes, call UI over lock screen; after call, phone returns to lock screen |
| 6 | B app swiped away; then force-stopped | Record whether it rings (OEM dependent; not guaranteed) |
| 7 | Decline from notification (app closed) | A sees "declined"; history on both |
| 8 | A hangs up while ringing / 45 s timeout | B "Missed call" notification; history "missed" |
| 9 | C calls B during A-B call | C sees "busy" |
| 10 | Wi-Fi → mobile on B mid-call | "Reconnecting…" then audio resumes (note seconds) |
| 11 | Airplane mode 5 s / 20 s on B | Recovers < 15 s grace; > 15 s call ends cleanly |
| 12 | Throttle one phone to ~100-300 kbit/s (OS/network tool) | Quality icon degrades; video lowers then pauses; audio continues |
| 13 | Settings → *Always use relay* on one phone | Call connects; diagnostics show relay |
| 14 | Block / contacts-only / non-searchable | Enforced |
| 15 | Language Persian and Dari | RTL on every screen incl. call screens; read all strings |
| 16 | 30-minute call each type | No drop; note battery/heat |
| 17 | Android 14+ call with app in background 5 min | Mic still active (foreground service) |
| 18 | Settings → *Test call alerts* | Push arrives on each network |
| 19 | Diagnostics → *Test call setup* with the other phone (app open, then closed on B) | B is asked to accept; both show path + setup time; no mic/camera used |
| 20 | Kill the network on A for 20 s while ringing | A reconnects; B's ring state is consistent; call can be cancelled cleanly |
| 21 | B swipes the app away, A calls, A hangs up in 5 s | B shows **one** "Missed call" notification and never rings late |
| 22 | Two providers registered on B (e.g. FCM + UnifiedPush overlay) | B rings once, not twice |
| 23 | Sign in, then disable the network for 40 minutes, re-enable | Still signed in; no Google prompt |
| 24 | Airplane mode, force-stop, cold start | Session kept, cached profile shown, "Reconnecting…" banner |

## 4. Connectivity plan: Iran, Afghanistan, Germany
The step-by-step procedure, recording template and decision table are in **IRAN_CONNECTIVITY_TESTING_GUIDE.md** (V4); the summary below is the earlier version.

Safety first: involve only informed volunteers; see IRAN_CONNECTIVITY.md §5.

**Vantage points** (each as sender and receiver where possible): 
* Iran: ≥2 mobile operators and ≥2 fixed-line/Wi-Fi providers; urban and non-urban if possible.
* Afghanistan: ≥2 mobile operators and ≥1 fixed/Wi-Fi.
* Germany: 1 mobile operator and 1 fixed/Wi-Fi (control group; also test an IPv6-only/NAT64 mobile network if available).

**Pairs:** Iran↔Afghanistan, Iran↔Germany, Afghanistan↔Germany, each over mobile↔mobile, Wi-Fi↔Wi-Fi, mobile↔Wi-Fi. Test at least morning, evening and night.

**Per run, in order** (stop and record at the first failure):
1. Google sign-in succeeds? (without VPN) 2. Diagnostics report (copy + send). 3. *Test call alerts*. 4. Voice call from a **closed** app. 5. Voice call, app open. 6. Video call. 7. Network switch during call. 8. Repeat 5 with *Always use relay*.
Also run `python -m app.healthcheck ...` from a machine on the same network if you have one.

**Pass criteria (define before testing; adjust deliberately):** connect ≤ 10 s in ≥ 90 % of attempts; voice usable (MOS-style 3/5 or better, no drops > 3 s); recovery from switch ≤ 15 s.

### Results template (fill from real tests only)
| Date/time | Caller (country/operator/type) | Callee (country/operator/type) | Sign-in OK | Candidate types seen | Push OK | Connect time | Voice OK | Video OK | Switch recovery | Notes / diagnostics ref |
|---|---|---|---|---|---|---|---|---|---|---|
| | | | | | | | | | | |
| | | | | | | | | | | |
