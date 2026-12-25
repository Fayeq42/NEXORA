> Superseded by `TWO_DEVICE_TESTING.md` at the repository root (V3). Kept for history.

# Testing

## Automated (written, NOT yet executed - run them)
```
cd backend && pip install -r requirements.txt && pytest -v     # API, signaling, call flow, rate limit, migration
cd android_app && flutter pub get && flutter test               # i18n parity, RTL for Dari/Persian
```
Backend tests use SQLite (aiosqlite) and a patched Google verifier; they do not touch PostgreSQL, Redis, Firebase or real WebRTC media.

## Two-device manual test (this is what proves calls work)
Prereqs: backend + coturn reachable over HTTPS/WSS, two Android 8+ phones, two Google accounts, Firebase configured.
1. Install the same APK on both. Sign in with account A / B. Set usernames. Settings -> Network diagnostics: expect server OK, signaling OK, STUN OK, TURN OK.
2. Foreground: A searches B's @username -> voice call -> B accepts. Check audio both ways, mute, speaker, duration. Repeat with video, flip camera, camera off.
3. Background: B presses Home, A calls -> notification/ring appears -> Answer from notification.
4. Locked: B locks the screen, A calls -> screen wakes with call UI; decline from notification; verify A sees "declined" and history on both.
5. Killed: B swipes the app away (and force-stop once) -> A calls -> verify ring. Note which OEMs fail.
6. Missed: A calls, hangs up before B answers -> B gets a "Missed call" notification; also let it ring 45 s.
7. Busy: A calls B, while talking C calls B -> C sees "busy".
8. Network: during a call B switches Wi-Fi -> mobile data; expect "Reconnecting" then recovery. Toggle airplane mode 5 s.
9. Different networks/carriers/countries: Wi-Fi vs mobile, and if possible a restrictive network. Record results in your own test log. Disable coturn and confirm failure is reported (diagnostics TURN = Failed).
10. Privacy: block a user; contacts-only; non-searchable; delete account.
11. Languages: switch to Persian and Dari; check RTL layout on every screen and the native notification text (follows device locale; Dari uses the Persian resources).

No international or real-device result exists for this build.
