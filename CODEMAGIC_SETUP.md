# CODEMAGIC_SETUP.md: building the NEXORA debug APK on Codemagic

**Status:** the workflow and scripts were validated only as far as this environment allows (YAML parsing, `bash -n`, execution of the shell logic against a *fake* `flutter`). **No real Flutter/Android build has been run.** The first Codemagic run is the first real test; expect to fix whatever it reports (see "What can still fail").

## Start a build
1. Push the repository (the folder that contains `codemagic.yaml` **and** `android_app/` must be the repository root).
2. Codemagic → *Add application* → choose your Git provider and repository → project type **Flutter App** → *Finish*. When asked how to configure, choose **codemagic.yaml** (not the Workflow Editor).
3. Open the app → *Start new build* → branch → workflow **NEXORA Android debug APK** → *Start new build*.
4. When it finishes, download `app-debug.apk` from *Artifacts* on the build page. Logs of each step are on the same page.

## Optional configuration (the build works without any of it)
Codemagic rejects empty variable values, so `codemagic.yaml` defines **no** variables by default; the build scripts treat missing ones as "not set".
| Setting | How to provide it | Effect if missing |
|---|---|---|
| `API_BASES` (e.g. `https://api.example.com,https://api2.example.net`) | uncomment `vars:` in `environment` of `codemagic.yaml` and give it a **real** value (public, not secret) | app uses the placeholder `https://api.example.com` |
| `GOOGLE_WEB_CLIENT_ID` (Web OAuth client ID) | same `vars:` block | Google Sign-In cannot return an ID token |
| Firebase push | Codemagic → *Environment variables* → create a group (e.g. `nexora_secrets`) with a **secure** variable `GOOGLE_SERVICES_JSON_BASE64` = `base64` of your `google-services.json` (package `com.nexora.nexora`); then uncomment the `groups:` lines | build succeeds **without** push; calls ring only while the app is open |

## Machine type
`mac_mini_m2` (Codemagic's default; available on all plans). `linux_x2`, `linux_x4` and `mac_mini_m4` require billing to be enabled for your team. If you have billing, you may change `instance_type` to `linux_x2`; I did not, because I cannot see your plan.

## What can still fail (honest list)
* **`flutter analyze` step**: errors fail the build by design (warnings/infos are printed but do not). The Dart code has never been analysed by a real Flutter SDK.
* **Gradle/Kotlin step**: the Kotlin overlay and the Gradle patch have never been compiled against a real Flutter-generated project.
* **compileSdk**: `tools/patch_gradle.py` sets the app to `max(flutter.compileSdkVersion, 35)` and raises any plugin module below 35 (e.g. `flutter_webrtc`, compiled against android-31) from `android/build.gradle(.kts)`. A step in the workflow installs Android platform 35 if the builder lacks it. Untested against a real Gradle run.
* **Flutter version**: `stable` moves. If a new release breaks a dependency, pin a version in `environment.flutter`.
* **Google Sign-In with a Codemagic debug APK**: Codemagic builders use a throw-away debug keystore, so the APK's SHA-1 changes between builds and will not match your Android OAuth client ("developer error 10"). Fixing that means configuring a fixed signing key, which was outside this task (signing configuration untouched).
* **Free-plan minutes** are limited; check your Codemagic account.
