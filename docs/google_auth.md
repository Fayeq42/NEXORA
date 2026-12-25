# Google sign-in
1. Google Cloud Console -> OAuth consent screen, then create two clients: **Web** (its ID goes in backend `GOOGLE_CLIENT_ID` and the app's `--dart-define=GOOGLE_WEB_CLIENT_ID`) and **Android** (package name + SHA-1 of your debug/release keystore).
2. The app sends the Google ID token to `POST /auth/google`; the backend verifies signature, audience and `email_verified`.
