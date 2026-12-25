# Optional: Huawei Push Kit (HMS) client
Not applied by default. Requires a Huawei developer account/AppGallery Connect project (availability for your region and account is something you must confirm yourself) and a Huawei device with HMS Core.
1. `tools/apply_android_overlay.sh --with-hms` copies `HmsRegistrar.kt` into the Kotlin sources.
2. Gradle (manual): add Huawei's Maven repository and the AGConnect plugin, `implementation("com.huawei.hms:push:<current version>")`, put `agconnect-services.json` in `android/app/`.
3. Manifest (manual): `<service android:name=".NexoraHmsService" android:exported="false"><intent-filter><action android:name="com.huawei.push.action.MESSAGING_EVENT"/></intent-filter></service>`
4. Backend: set `HMS_APP_ID`, `HMS_CLIENT_ID`, `HMS_CLIENT_SECRET`. Build the app with `--dart-define=HMS_APP_ID=<id>`.
5. IMPORTANT: Huawei documents that high-urgency data messages (needed so a call can ring promptly) may require a special permission to be granted by Huawei. Without it messages can be delayed. Confirm in the current Huawei documentation.
Status: written from documentation, never compiled, never delivered a message.
