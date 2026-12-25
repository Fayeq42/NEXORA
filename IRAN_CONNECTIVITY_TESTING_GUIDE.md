# IRAN_CONNECTIVITY_TESTING_GUIDE.md (V4)

Purpose: find out, with evidence, whether NEXORA works for users on specific networks in Iran, Afghanistan and Germany, and **which dependency fails first**. Nothing here has been run; every table is empty until you fill it. **Do not state that NEXORA works in Iran until this guide has been completed on real Iranian networks and devices.**

## 0. Safety and ethics (read first)
Use only informed, consenting volunteers who understand that using or testing communication tools can carry legal or personal risk where they live. Do not ask anyone to circumvent controls. Do not collect phone numbers, contacts, message content or exact locations. Store results without names; reports from the app contain no credentials, tokens or e-mail addresses. Delete raw test accounts afterwards (Settings → Delete account).

## 1. Prepare
* One release APK for everyone; backend with `/metrics` and logs on; run `python -m app.healthcheck ...` from outside the country (all green first).
* Testers install the APK (sideloading may be needed) and have a Google account created beforehand.
* Provide `tools/reachability.py` (single file) to volunteers who can run Python (laptop/Termux).

## 2. Per network, in this exact order (stop at the first blocker and record it)
| Step | How | Pass criteria | If it fails, it means |
|---|---|---|---|
| A. Baseline reachability **without the app** | `python3 reachability.py --nexora https://api.example.com --nexora https://api2.example.net --family both --json out.json` | Every row `OK`, or note the **stage** that fails | `dns` fail → resolver/poisoning; `tcp` fail → IP/port blocked; `tls` fail → handshake interference or interception; `http` fail → application-level block |
| B. Google sign-in | Open app → Continue with Google (no VPN) | Account picker appears and sign-in completes ≤ 60 s | Compare with step A rows for `accounts.google.com`; app shows the explanation card |
| C. In-app diagnostics | Settings → Network diagnostics → Run → Copy report (+ Send report when signed in) | See NETWORK_DIAGNOSTICS.md | – |
| D. Push | Settings → Test call alerts, with the app (1) open, (2) in background, (3) swiped away, (4) screen locked | Alert arrives within 10 s | Provider row in Diagnostics shows which provider registered; compare `fcm_mtalk_*` rows |
| E. **Test call setup** (two devices) | Diagnostics → "Test call setup with another device" → their @username → they accept | Result card shows setup time, path (direct/relay + protocol), RTT/loss | Proves signaling + ICE/TURN + DTLS + data transport end-to-end. It does **not** test mic/camera/speaker |
| F. Real calls | Voice, then video, closed-app callee, 10-minute call, Wi-Fi↔mobile switch | Connect ≤ 10 s; voice usable; recovery ≤ 15 s | – |
| G. Repeat with *Always use relay* and again at another time of day | | | Distinguishes direct-path failures from relay failures |

## 3. Matrix to cover (each cell = one record)
Networks: **Iran** ≥2 mobile operators + ≥2 fixed/Wi-Fi providers; **Afghanistan** ≥2 mobile + ≥1 fixed; **Germany** 1 mobile + 1 fixed (control). Pairs: Iran↔Afghanistan, Iran↔Germany, Afghanistan↔Germany; mobile↔mobile, Wi-Fi↔Wi-Fi, mixed. Times: morning, evening, night; repeat on another day (availability changes).

## 4. Record (copy as CSV)
`date_utc,country,operator,network_type,device,android,tool_reachability_failed_stages,google_signin(ok|fail:reason),diagnostics_report_ref,fcm_token(ok|fail),push_test(ok|fail|n/a),testcall_path(direct|relay-udp|relay-tcp|relay-tls),testcall_setup_ms,testcall_rtt_avg_ms,testcall_loss,call_connect_s,call_quality_1to5,notes`

## 5. Decision guide
| Observation | Likely cause | What to do |
|---|---|---|
| Google rows fail at `dns/tcp/tls`, NEXORA rows OK | Google reachability on this network | Document; sign-in impossible here without outside help. Existing sessions keep working |
| NEXORA rows fail, Google OK | Your domains/IPs filtered | Add/rotate domains/IPs (`API_ENDPOINTS`), re-test; do not rely on one IP |
| API OK, WSS fails | WebSocket/443 handling on the path | Test another hostname/port; check proxies |
| STUN fails, TURN-TLS-443 OK | UDP filtered | Expected; check call quality on TCP/TLS relay |
| All TURN fail, STUN OK | TURN ports/credentials/clock | Check `healthcheck` from outside; TURN secret/realm; server clock (credentials are time-limited) |
| FCM rows fail or token fails, WSS OK | Google push unreachable | Calls ring only while app is open; consider HMS/UnifiedPush where applicable; document |
| Push OK on Wi-Fi, fails on mobile (or reverse) | Operator-specific filtering | Record operator; no fix on our side |
| Test call OK, real call has no audio | Device audio/permission/routing | Treat as app bug; capture logs |

## 6. V5: sign-in method tests (run per network, in this order)
Run these **in addition to** section 2; they separate three questions that are easy to confuse: *can the user sign in with Google*, *can the user receive and read our e-mail*, and *does an existing session survive*.
| Step | How | Pass criteria | Notes |
|---|---|---|---|
| S1. Google sign-in | Continue with Google, no VPN | Account picker + sign-in ≤ 60 s | Compare with `reachability.py` rows for `accounts.google.com` |
| S2. Mailbox provider reachable? | `python3 reachability.py --mail --family both` on that network | Rows for the user's mailbox provider are OK (DNS→TCP→TLS→HTTP) | A user cannot read verification mail if their provider is unreachable. Also test with the provider the volunteer actually uses (domestic providers included) |
| S3. Server SMTP path (from the server) | `python3 tools/smtp_check.py --host … --send-to <test mailbox>` | all stages OK | Tests only OUR outbound leg |
| S4. Delivery | Register with email; note minutes until the mail arrives (inbox vs spam) in each mailbox provider | arrives ≤ 5 min, not in spam | Repeat per provider; failures here are **deliverability**, not network |
| S5. Open the link vs paste the token | Tap the link in a browser; separately use *I have a code from the email* | Either works | Browser needs our domain; the token path needs only the API |
| S6. Sign in with email, then recovery | Login; *Forgot password* → reset via link and via token | Both succeed; old password/sessions rejected | |
| S7. Throttle check | 6 wrong passwords | 429 after 5, correct password accepted after the window | Do not run against other people's accounts |
| S8. **Session survival** | Signed in on Wi-Fi; switch off all data for 40 min; restart the app offline; re-enable | Still signed in, cached profile shown, no Google/email prompt | Core V4/V5 guarantee |
| S9. Logout is immediate | Sign out on phone A; call `/me` with A's old access token (or use a second device list) | A's token rejected at once; sockets closed | Needs test tooling |
| S10. Linking | Google user adds email (re-auth with Google, verify mailbox); then sign in with email; and the reverse | Same username/contacts/history | Requires Google reachability at linking time |
Extra CSV columns: `google_signin, mailbox_provider, mailbox_reachable, smtp_ok, mail_minutes, mail_in_spam, link_opened, token_pasted, reset_ok, offline_session_ok`.

## 7. Reporting
Publish only aggregate, dated facts ("operator X, mobile data, 2026-MM-DD: Google sign-in failed at TLS; NEXORA API OK; TURN-443 OK"). Never generalize to "works in Iran".
