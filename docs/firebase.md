# Firebase / FCM setup (required for calls while the app is closed or the phone is locked)

Credentials you must create yourself (none are in this repository):

| Credential | Where it comes from | Where it goes |
|---|---|---|
| `google-services.json` | Firebase console -> Project settings -> Android app (package `com.nexora.nexora`) | `android_app/android/app/google-services.json` (git-ignored) |
| Service-account JSON | Firebase console -> Project settings -> Service accounts -> Generate key | `./secrets/firebase-service-account.json`; mounted read-only at `/secrets` and referenced by `FIREBASE_CREDENTIALS_FILE` |
| Web OAuth client ID | Google Cloud -> Credentials (see google_auth.md) | backend `GOOGLE_CLIENT_ID`; app `--dart-define=GOOGLE_WEB_CLIENT_ID=...` |
| SHA-1 of your signing key | `keytool -list -v -keystore ...` | Android OAuth client AND the Firebase Android app |

Flow: backend sends a **data-only, high-priority** FCM message (`incoming_call`, `call_cancel`). `NexoraFcmService.kt` receives it
even when Flutter is not running and starts a self-managed Telecom call, which posts the full-screen incoming-call notification.
The payload contains a 90-second action token and `decline_url` so the notification's Decline button works without the app.
Set `PUBLIC_BASE_URL` on the backend or the native Decline button cannot reach the server (the app still rejects via WebSocket when it is running).

Notes
- `tools/apply_android_overlay.sh` removes firebase_messaging's own service from the manifest so `NexoraFcmService` is the only handler. If you add other FCM features later, re-check this.
- Firebase `onTokenRefresh` is observed in Dart; the token is also re-registered on every app start/resume.
- If `google-services.json` is missing the app still runs; Settings shows a notice and calls only ring while the app is open.
- Android 14+: full-screen intents may need user approval (Settings screen links to the system page). Aggressive OEM battery managers (Xiaomi, Huawei, Oppo...) can still delay FCM; test on your target devices.
