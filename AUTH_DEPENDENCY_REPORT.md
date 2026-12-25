# AUTH_DEPENDENCY_REPORT.md (V4)

**V5 update.** You authorised an optional **e-mail + password** method. Google Sign-In stays primary and unchanged; users can now choose either, and link both to one account (§8). The Google dependency of the *Google* method is unchanged, but a user who cannot reach Google can use e-mail instead, **provided e-mail itself works for them** (§9, separately untested). Original V4 text follows.

**Bottom line (V4).** Google Sign-In was the only way to *create a session*. V4 therefore did not remove the dependency; it (1) limits it to the moments it is truly needed, (2) makes an existing session survive outages, (3) makes the server tolerant of brief Google outages, and (4) tells the user *which* side is failing. **Whether Google sign-in works on any given Iranian network has not been measured by this project and must be tested** (see IRAN_CONNECTIVITY_TESTING_GUIDE.md).

## 1. Where Google is needed
| Step | Who talks to Google | When | If Google is unreachable |
|---|---|---|---|
| Account picker, consent, ID token | **The phone** (Google Play services; the Google account itself) | Only when signing in | No new session can be created. The app bounds the wait (60 s, cancellable), explains the failure and runs staged checks (see §3) |
| Verify the ID token | **NEXORA server** → Google signing keys (`googleapis.com/oauth2/v1/certs`) | Each sign-in, keys cached (1 h; stale keys reused up to 24 h if Google is unreachable from the server) | Server answers `503 google_unavailable` (not "invalid token") so the app can say so; signature/audience/issuer/expiry checks are never skipped |
| Everything after sign-in: API, WebSocket signaling, calls, TURN credentials, token refresh | **NEXORA servers only** | Always | No Google involvement |
| Push alerts for a closed app (FCM) | Phone and server ↔ Google | Per call | Calls ring only while the app is open (see PUSH_PROVIDER_COMPATIBILITY.md) |

A user who is already signed in does **not** need Google again until the session ends.

## 2. Session behaviour during network problems (implemented in V4)
* Access token: 15 min. Refresh token: 30 days, rotated on each use (sliding), reuse of a rotated token revokes all of that user's sessions.
* **An outage can never log a user out.** Only an explicit `401` from NEXORA's refresh endpoint ends a session. Timeouts, DNS/TLS failures, `429` and `5xx` leave the stored tokens untouched; the request reports "network error" instead (previously a failed refresh looked like a 401 and the user was sent to Google sign-in while possibly unable to reach Google).
* Offline app start keeps the session and shows the last known profile (cached locally in secure storage); the banner "Reconnecting to server…" appears.
* After 30 days without any successful refresh, or after revocation/logout/account deletion, the session is over: the sign-in screen explains this ("Your NEXORA session ended…") instead of silently showing a login page.
* A signaling-socket handshake failure triggers a token refresh attempt, and `auth.expired` only if the server *rejected* the refresh token.

## 3. What the user sees when sign-in fails
Bounded wait (no endless spinner) + one message + evidence:
| Condition | Message |
|---|---|
| Google picker/auth does not answer in 60 s | Google may be unreachable from this network |
| Google Sign-In reports a network error | Google services may be blocked/unreliable here |
| Developer error 10 (SHA-1/client ID mismatch) | Build misconfigured, *not* your network |
| Google OK but NEXORA server unreachable from the phone | Server unreachable |
| NEXORA server cannot reach Google (503) | Try again in a moment |
| Token rejected (401) | Try again |
After any failure the app runs two **staged** probes (DNS → TCP → TLS → HTTP): Google's OpenID discovery document and the NEXORA health endpoint, and states whether Google is down, NEXORA is down, both, or neither. These probes run from the app process; Google Play services may use other hosts/IPs, so a pass does not prove sign-in will work. A "Diagnostics" button opens the full checks without needing an account.

## 4. What is publicly reported (research done for V4; secondary sources, not verified by this project)
Search was performed on 2026-12-23. I could not find a measurement that directly answers "is `accounts.google.com` reachable from Iranian mobile and Wi-Fi networks today"; the sources below describe the surrounding situation. Treat each as a hypothesis to test.
| Finding | Source (type) | Confidence |
|---|---|---|
| Iran had a national internet shutdown in January 2026 and a further, wider one from 28 February; one outlet refers to an 88-day blackout followed by partial restoration (exact dates differ by source) | Filterwatch investigative report <https://filter.watch/english/2026/03/10/investigative-report-irans-strategic-internet-shutdown-of-february-28/>; Wikipedia summary <https://en.wikipedia.org/wiki/2026_Internet_blackout_in_Iran>; Iran News Update | Medium: multiple outlets agree on the broad shape |
| Afterwards access is described as **tiered / whitelist-based**: some users and services have international access, most are limited | Rest of World <https://restofworld.org/2026/iran-blackout-tiered-internet/>; CNN (2026-05-10) <https://www.cnn.com/2026/05/10/middleeast/iran-internet-pro-blackout-access-vpn-intl>; Freedom House *Freedom on the Net 2026* <https://freedomhouse.org/country/iran/freedom-net/2026>; trackers such as <https://www.privacyaffairs.com/internet-shutdowns/> | Medium |
| Technical analysis of the January 2026 shutdown and the filtering methods used | arXiv 2603.28753 <https://arxiv.org/html/2603.28753v1> | Medium (preprint) |
| FCM was reported restricted for Iranian users by Google in 2022 (sanctions-related) | Digiato <https://digiato.com/article/2022/08/09/firebase-cloud-messaging-banned-in-iran-by-google> | Low-medium (single tech outlet; status since then unknown) |
| One explainer says that after the 2026 restoration Firebase push stopped working and Google-based SMS verification failed for users inside Iran | <https://vpnrice.com/news/iran-internet-shutdown-2026-explained> | **Low**: commercial VPN site, uncorroborated here |
| Services of Google have been listed as blocked or whitelisted at different times; a third-party monitor page appears to list some Google properties among blocked services (the page was ambiguous); older reports (2012) show Google/Gmail were blocked before | <https://vpnalert.com/tools/censorship-monitor/iran/> (low reliability), Al Jazeera 2012 <https://www.aljazeera.com/news/2012/9/24/iran-blocks-access-to-google-and-gmail>, US-sanctions availability sheet (community) | Low: conflicting, time-dependent |
Interpretation for engineering: reachability of Google (and of *your* domains/IPs) can vary **per operator, per user tier, per day**. No design can promise it; measure per network and keep measuring.

## 5. Decisions that need *your* explicit approval (status after V5)
* ~~A second sign-in method~~ **approved and implemented in V5: e-mail + password (§8).** Still not implemented and still needing approval: passkeys/WebAuthn, e-mail magic links as a sign-in (not just verification), other identity providers. Phone/SMS/WhatsApp/OTP remain excluded.
* Longer refresh-token lifetime (e.g. 90 days) to survive longer outages, at the cost of a larger theft window.
* Hosting any NEXORA server inside Iran for domestic reachability: it would not remove the Google dependency, would place user metadata under Iranian jurisdiction, and needs legal and safety review first. Not recommended without it.

## 6. Security properties kept
Server-side verification of the Google ID token (signature, audience, issuer, expiry, `email_verified`), refresh rotation + reuse detection, HTTPS/WSS only (clients reject http/ws endpoint lists), rate limiting on `/auth/*`, no secrets in the app, no insecure fallback, no token minted without a valid Google token. The certificate cache never extends trust beyond 24 h and never bypasses signature validation.

## 7. Verification status
Executed here (stdlib tests): certificate caching, stale-key reuse and its 24 h limit, non-200 not cached, error classification (unreachable vs invalid token). Written but **not run** (needs pytest/deps): `/auth/google` → 503, existing session works while Google verification is down. **Not tested anywhere:** real Google Sign-In, Play services behaviour, any Iranian network.

## 8. V5: e-mail + password, account linking, sessions
**Choice.** The welcome/sign-in screen offers *Continue with Google* and *Continue with email*. Either creates a working account; both can be attached to one account later (Settings → Sign-in methods).
**E-mail registration.** `POST /auth/email/register` creates the account and sends a verification link (24 h, single use). The link opens a minimal no-JavaScript web page on the NEXORA domain with a *Confirm* button (a POST, so mail scanners that pre-fetch links cannot consume the token); the app also accepts the pasted token. **Unverified addresses cannot sign in.** Passwords: Argon2id, min 10 characters, common-password list, no truncation. Brute force: IP and per-account throttles, no permanent lock-out. Responses are identical for known and unknown addresses; a known address receives an "account exists" notice instead.
**Recovery.** `POST /auth/password/forgot` (always 202) → single-use 30-minute link/token → new password → **all sessions of the account end**, a notice e-mail is sent. Google-only addresses receive a message saying to sign in with Google. There is no SMS or phone recovery by design: **an e-mail account whose mailbox is lost cannot be recovered**.
**Account linking (never by e-mail equality).**
| Case | Requirement | Result |
|---|---|---|
| Google user adds e-mail sign-in | access token **and** a fresh Google ID token of the same Google identity, new e-mail + password, then verify the mailbox | Credential attached to the same account; unusable until verified |
| E-mail user adds Google | verified e-mail credential, current password **and** a Google ID token | Google identity attached to the same account |
| Google identity already owns another NEXORA account | | `409 google_account_in_use`: **no merge**; the user must choose which account to use |
| E-mail address already belongs to another account | | silent notice to that mailbox; no merge, no disclosure |
| Google login whose verified e-mail equals an e-mail account's | | Separate new account; the app explains how to get one account (sign in with e-mail, add Google) |
| Unlink | proof of the other method; at least one method must remain | all sessions ended, fresh session issued |
Username, contacts, blocks, call history and privacy settings stay on the same `users` row (covered by a written test).
**Sessions (all methods).** Access token 15 min bound to a session family; refresh 30 days, rotated, reuse of a rotated token ends that login only; **logout, logout-all, revoke-device, password change/reset end access immediately** and close live sockets; `GET /auth/sessions` lists devices. V4's offline guarantees are unchanged and now stronger: refresh is single-flight; only an explicit 401 from NEXORA ends a session; network failures, 429 and 5xx never do; the cached profile is kept; the connection banner shows reconnection.

## 9. E-mail dependency (separate from Google; NOT tested in Iran or anywhere real)
E-mail sign-in replaces "can the phone reach Google?" with a different chain. Each link can fail independently:
1. **NEXORA server → SMTP relay**: hosting providers often block or throttle outbound SMTP; use an authenticated relay/submission port (587/465) and test with `tools/smtp_check.py` (executed here only against a fake server).
2. **Delivery**: SPF/DKIM/DMARC alignment, sender reputation and spam filtering decide whether the mail arrives. Delivery to Gmail/Outlook/Yahoo/Proton and to providers popular in Iran, Afghanistan and Germany is **unknown** until tested with real mailboxes. Mail from a new domain is often filtered.
3. **Recipient reads the mail**: the user must open their mailbox from their own network. A Gmail/Google-hosted address is itself affected by any Google blocking, so it may not help users who cannot reach Google. Mailbox providers reachable on the user's network are the practical requirement; `tools/reachability.py --mail` measures web access to common providers.
4. **Opening the link**: the link goes to NEXORA's own domain (same reachability as the API). If the browser cannot open it, the pasted-token path in the app works instead (it uses the API like everything else).
5. **No fallback channel**: no SMS, WhatsApp or phone number, by your decision.
Operationally the e-mail path is free to develop (console/memory backends, local fake SMTP in tests) but needs a real SMTP provider in production (cost and sending limits vary by provider).

## 10. Verification status after V5
Executed: key caching/classification (V4) and, for V5, dependency-free tests of e-mail validation (found and fixed a real bug), password policy, templates, SMTP client against a fake server, log redaction, WebSocket tickets, production-config guard and the SMTP checker. **Written but not run** (need `pip install -r requirements.txt`): registration/verification/login/throttling/reset/change/linking/unlinking/sessions/ticket/web-page/maintenance/privacy/upload/push-token tests, Argon2 hashing. **Not tested at all:** real Google Sign-In, real SMTP delivery, any user's mailbox, any Iranian network.
