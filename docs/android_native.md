# Android native layer (Kotlin, `android_app/android_overlay`)

- `NexoraFcmService` - receives FCM data messages. Ignores `incoming_call` while the app UI is in the foreground (WebSocket path shows the in-app screen).
- `NativeBridge` - notification channels (incoming/missed/ongoing), full-screen incoming notification (`CallStyle` on Android 12+), missed-call notification, shared state.
- `CallConnectionService` + `NexoraConnection` - **self-managed Telecom** integration (`CAPABILITY_SELF_MANAGED`, `MANAGE_OWN_CALLS`): incoming and outgoing calls are registered with the system so audio focus, Bluetooth headset buttons, and call conflicts with GSM calls are handled by Android. Falls back to a plain full-screen notification if Telecom rejects the call.
- `CallActionReceiver` - Decline / Hang-up notification buttons.
- `AudioRouter` - earpiece / speaker / Bluetooth / wired routing (`setCommunicationDevice` on API 31+, SCO on older) and a device-change callback.
- `MainActivity` - Flutter channel `nexora/native`; shows over the lock screen **only** when launched from a call action, and drops that flag (returning to the keyguard) when the call ends.

Minimum SDK is 26 (adaptive icon only, Telecom self-managed).

## Known risks that need on-device verification
1. Background microphone/camera during a call on Android 14+ (foreground-service type rules). Telecom self-managed calls should keep the process eligible, but this is unverified.
2. Answering from a Bluetooth headset while the app is in the background: `startActivity` from `onAnswer()` can be blocked by background-activity-start limits on some devices.
3. OEM battery optimisation may delay or drop FCM.
4. flutter_webrtc also manages `AudioManager` modes; routing via `AudioRouter` has not been run against it.
