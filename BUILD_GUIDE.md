# BUILD_GUIDE.md (V5)

Goal: take this repository to a debug APK, passing tests and a migrated database on **Linux, Windows or macOS**. **None of these steps has been executed on a machine with Flutter/Android installed** (the authoring environment had only Python and a JDK). The Python-only parts were executed (see BUILD_STATUS.md); everything else is documented from the tools' public behaviour and may need small adjustments. If a step fails, `build-logs/` holds the full output; the troubleshooting table in §8 lists the failures I consider most likely.

## 1. What you need
| Tool | Version | Needed for |
|---|---|---|
| Python | 3.11+ (3.12 used here) | backend, tests, helper tools |
| Flutter SDK | stable, Dart ≥ 3.4 (3.24 or newer recommended) | the app |
| JDK | 17 or newer (21 works) | Gradle / Android build |
| Android SDK | platform 34/35, build-tools, cmdline-tools, platform-tools | APK |
| Google Play system image **or** a phone with Google Play services | | Google Sign-In and FCM do not work on plain AOSP emulator images |
| Docker (optional) | any recent | PostgreSQL/Redis/coturn stack |
| Git, a Firebase project (optional) | | push notifications (`google-services.json`) |
Check what you have: `scripts/check_env.sh` (Linux/macOS/WSL/Git-Bash) or `scripts\check_env.ps1` (Windows). It lists what is missing and exits non-zero.

## 2. Linux (Debian/Ubuntu example)
```
sudo apt install -y git curl unzip xz-utils zip libglu1-mesa openjdk-17-jdk python3 python3-venv python3-pip
# Flutter: https://docs.flutter.dev/get-started/install/linux  (download the stable tarball, add flutter/bin to PATH)
# Android SDK: install Android Studio (or the command-line tools), then:
export ANDROID_HOME=$HOME/Android/Sdk ; export PATH=$PATH:$ANDROID_HOME/cmdline-tools/latest/bin:$ANDROID_HOME/platform-tools
sdkmanager "platform-tools" "platforms;android-34" "platforms;android-35" "build-tools;34.0.0"
flutter config --android-sdk "$ANDROID_HOME" ; flutter doctor --android-licenses ; flutter doctor
```
## 3. Windows 10/11
1. Install **Git for Windows**, **Python 3.12** (tick "Add to PATH"), **JDK 17+** (e.g. Temurin), **Android Studio** (it installs the SDK; open *SDK Manager* → install Platform 34/35 + Command-line Tools), **Flutter** (unzip to `C:\src\flutter`, add `C:\src\flutter\bin` to PATH).
2. Environment variables: `ANDROID_HOME=C:\Users\<you>\AppData\Local\Android\Sdk`, `JAVA_HOME=<jdk folder>`.
3. In PowerShell: `flutter doctor --android-licenses` then `flutter doctor`.
4. Run scripts with: `powershell -ExecutionPolicy Bypass -File scripts\check_env.ps1` (or `Set-ExecutionPolicy -Scope Process Bypass` first). Keep the repository in a **short path** such as `C:\src\nexora` (long paths break Gradle/Flutter on Windows).
5. The backend also runs under WSL2 (Ubuntu) using the Linux commands; Docker Desktop works for the compose stacks.

## 4. Android development environment
* **Physical phone (recommended for this project):** enable Developer options → USB debugging, `adb devices` shows it, `flutter run` or `adb install -r build/app/outputs/flutter-apk/app-debug.apk`. Calls, Bluetooth routing, lock-screen behaviour and push **cannot** be judged on an emulator.
* **Emulator:** create an AVD with a **"Google Play"** system image (API 34+). Camera/microphone are emulated; FCM and Google Sign-In need the Play image and a signed-in Google account on it.
* **Building on the phone itself (Termux) is not supported** by this project: Flutter's Android toolchain is not available there. You can, however, run `tools/reachability.py` and `tools/smtp_check.py` in Termux with plain Python.
* Debug keystore SHA-1 (needed for Google Sign-In and Firebase): `cd android_app/android && ./gradlew signingReport` (Windows: `gradlew.bat signingReport`) after the first build, or `keytool -list -v -keystore ~/.android/debug.keystore -alias androiddebugkey -storepass android -keypass android`.

## 5. The scripts
| Purpose | Linux/macOS/WSL | Windows PowerShell |
|---|---|---|
| Check tools | `scripts/check_env.sh [--android\|--backend]` | `scripts\check_env.ps1` |
| Flutter dependencies | `scripts/flutter_deps.sh` | `scripts\flutter_deps.ps1` |
| Flutter analysis (infos don't fail) | `scripts/flutter_analyze.sh` | `scripts\flutter_analyze.ps1` |
| Flutter tests | `scripts/flutter_test.sh` | `scripts\flutter_test.ps1` |
| Android compile + APK | `scripts/android_build.sh [debug\|release]` | `scripts\android_build.ps1 -Mode debug` |
| Backend tests | `scripts/backend_test.sh [--stdlib-only]` | `scripts\backend_test.ps1 [-StdlibOnly]` |
| Database migrations | `scripts/db_migrate.sh [upgrade\|downgrade\|check\|status]` | `scripts\db_migrate.ps1 -Action upgrade` |
| Everything, stop on first failure | `scripts/all.sh` | `scripts\all.ps1` |
Logs: `build-logs/*.log`; APK checksum: `build-logs/apk_<mode>.sha256`. `android_build` generates `android_app/android/` with `flutter create` the first time, copies the Kotlin/manifest/resources overlay, and runs `tools/patch_gradle.py` (minSdk 26, Firebase Messaging dependency, `google-services` applied only when `google-services.json` exists, so a build without Firebase still compiles; calls then ring only while the app is open).

## 6. End-to-end (fresh machine)
```
scripts/check_env.sh
scripts/backend_test.sh                       # creates backend/.venv, installs requirements, runs stdlib tests + pytest
scripts/db_migrate.sh check                   # migrations vs models
cp .env.example .env && docker compose -f docker-compose.dev.yml up --build     # API on :8000
export API_BASES=http://10.0.2.2:8000 ; flutter ... --dart-define=ALLOW_CLEARTEXT=true    # emulator -> host, DEV ONLY
scripts/flutter_analyze.sh && scripts/flutter_test.sh
API_BASES=https://api.example.com GOOGLE_WEB_CLIENT_ID=<web client id> scripts/android_build.sh debug
```
Debug builds against a local HTTP backend need cleartext: add `--dart-define=ALLOW_CLEARTEXT=true` by editing `android_build.sh` locally, or run `flutter run` with the same define; never ship it. (Android also blocks cleartext by default: for local testing set `android:usesCleartextTraffic="true"` in the debug manifest only.)
Configuration reference: `docs/firebase.md`, `docs/google_auth.md`, `DEPLOYMENT_GUIDE.md`.

## 7. Release signing (manual, not automated)
```
keytool -genkey -v -keystore ~/nexora-release.jks -keyalg RSA -keysize 4096 -validity 10000 -alias nexora
```
Create `android_app/android/key.properties` (never commit): `storePassword=…`, `keyPassword=…`, `keyAlias=nexora`, `storeFile=/path/nexora-release.jks`. In `android/app/build.gradle.kts` add (adapt for Groovy):
```kotlin
val ks = java.util.Properties().apply { rootProject.file("key.properties").takeIf { it.exists() }?.inputStream()?.use { load(it) } }
android {
    signingConfigs { create("release") { keyAlias = ks["keyAlias"] as String?; keyPassword = ks["keyPassword"] as String?; storeFile = (ks["storeFile"] as String?)?.let { file(it) }; storePassword = ks["storePassword"] as String? } }
    buildTypes { release { signingConfig = signingConfigs.getByName("release") } }
}
```
Add the **release** key's SHA-1 to Firebase and to the Android OAuth client. Without this, `release` builds are signed with the debug key (fine for testing, not for distribution).

## 8. Gradle / compatibility problems (likely, from experience with these libraries; unverified here)
| Symptom | Likely cause / fix |
|---|---|
| `Manifest merger failed … minSdkVersion 21 cannot be smaller than 26` | `patch_gradle.py` did not change `minSdk`; set `minSdk = 26` in `android/app/build.gradle(.kts)` manually |
| `Plugin com.google.gms.google-services not found` | settings/root declaration missing: re-run `tools/patch_gradle.py android`, or follow `docs/firebase.md` |
| `google-services.json is missing` | the conditional apply was not applied (file name/location): the file must be `android/app/google-services.json` |
| Duplicate class `com.google.firebase…` / version conflicts | align versions: let `firebase_core`/`firebase_messaging` choose the BoM, or change the version in `patch_gradle.py` (`FCM`) |
| `flutter_webrtc is currently compiled against android-31` / `requires … compile against version 33/34 or later` | A plugin module declares an old `compileSdk`. `tools/patch_gradle.py` raises it to 35 from the root `android/build.gradle(.kts)` (and the app to ≥ 35). If it still appears, check that the `NEXORA: compileSdk` block exists in that file and that Android platform 35 is installed (`sdkmanager "platforms;android-35"`) |
| `Android Gradle plugin requires Java 17` | `JAVA_HOME` points at JDK 11; install/point to 17+ (`flutter config --jdk-dir`) |
| `Unsupported class file major version` / Kotlin plugin errors | Gradle/AGP/Kotlin mismatch: upgrade Flutter (`flutter upgrade`) so the template matches your JDK |
| `Execution failed for task :app:processDebugMainManifest … tools:node` | namespace `xmlns:tools` missing or another plugin renamed its FCM service: inspect the merged manifest report |
| `Unresolved reference: R` in Kotlin | `namespace` ≠ `com.nexora.nexora`: create the project with `--org com.nexora --project-name nexora` (the scripts do) |
| `Unresolved reference: CallStyle / canUseFullScreenIntent` | `compileSdk` < 34: set `compileSdk = 35` |
| `Out of memory` / daemon dies | in `android/gradle.properties`: `org.gradle.jvmargs=-Xmx4G` |
| `flutter_webrtc` NDK/ABI errors | install NDK (SDK Manager) or build `--target-platform android-arm64` |
| Windows: path too long | move the repo to `C:\src\nexora`, enable long paths |
| Sign-in dialog shows "developer error 10" | SHA-1 / package name / Web client ID mismatch (docs/google_auth.md) |

## 9. Backend only
`scripts/backend_test.sh --stdlib-only` needs nothing but Python and runs the 60+ dependency-free tests. The full suite needs `pip install -r requirements.txt -r requirements-dev.txt` (Argon2, FastAPI, SQLAlchemy…). Production start: `docker compose up -d --build` (migrations run on start), `python -m app.maintenance` daily (purges expired tokens/sessions and abandoned unverified registrations).
