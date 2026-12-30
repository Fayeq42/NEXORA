#!/usr/bin/env bash
# Applies the NEXORA native Android layer to the Flutter project in <repo>/android_app.
#
#   tools/apply_android_overlay.sh [--with-hms] [--with-unifiedpush]
#
# * Works from ANY directory: every path is derived from this script's own location.
# * Generates android_app/android/ ONLY if it does not exist, and does so in a temporary directory, copying back
#   nothing but android/. `flutter create` therefore can never add, change or overwrite files in lib/, test/,
#   pubspec.yaml or anywhere else in your project (it would otherwise add a default test/widget_test.dart that
#   breaks `flutter analyze`).
# * Copies the Kotlin/manifest/resources overlay, runs tools/patch_gradle.py, then VERIFIES the result and
#   proves that no pre-existing project file outside android/ changed.
# * Compatible with bash 3.2 (macOS) and bash 4/5 (Linux); no arrays, no `set -u` pitfalls.
set -Eeuo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"
APP="$ROOT/android_app"
OVERLAY="$APP/android_overlay"
OPTIONAL="$APP/android_overlay_optional"
PATCHER="$SCRIPT_DIR/patch_gradle.py"
ANDROID="$APP/android"
MAIN="$ANDROID/app/src/main"
KOTLIN="$MAIN/kotlin/com/nexora/nexora"
OVERLAY_KOTLIN="$OVERLAY/app/src/main/kotlin/com/nexora/nexora"

info() { echo "[overlay] $*"; }
die()  { echo "[overlay] ERROR: $*" >&2; exit 1; }
trap 'echo "[overlay] ERROR: failed at line $LINENO (exit $?)" >&2' ERR

# ---------------------------------------------------------------- 1. required inputs
info "repository root: $ROOT"
[ -f "$APP/pubspec.yaml" ]  || die "Flutter project not found: $APP/pubspec.yaml"
[ -f "$PATCHER" ]           || die "missing $PATCHER"
[ -f "$OVERLAY/app/src/main/AndroidManifest.xml" ] || die "missing overlay manifest: $OVERLAY/app/src/main/AndroidManifest.xml"
for k in MainActivity NativeBridge NexoraConnection NexoraFcmService CallConnectionService CallActionReceiver CallForegroundService AudioRouter; do
  [ -f "$OVERLAY_KOTLIN/$k.kt" ] || die "missing overlay Kotlin source: $OVERLAY_KOTLIN/$k.kt"
done
for r in mipmap-anydpi-v26/ic_launcher.xml mipmap-anydpi-v26/ic_launcher_round.xml drawable/ic_stat_nexora.xml drawable/ic_launcher_foreground.xml values/strings.xml values/colors.xml; do
  [ -f "$OVERLAY/app/src/main/res/$r" ] || die "missing overlay resource: $OVERLAY/app/src/main/res/$r"
done
PY="$(command -v python3 || command -v python || true)"
[ -n "$PY" ] || die "python3 not found (needed for tools/patch_gradle.py)"

# ---------------------------------------------------------------- 2. fingerprint the existing project (everything except generated dirs)
snapshot() {
  ( cd "$APP" && find . \( -path ./android -o -path ./build -o -path ./.dart_tool \) -prune -o -type f -print \
      | LC_ALL=C sort | while IFS= read -r f; do cksum "$f"; done )
}
BEFORE="$(snapshot)"

# ---------------------------------------------------------------- 3. generate android/ only if it is genuinely missing
has_app_gradle() { [ -f "$ANDROID/app/build.gradle.kts" ] || [ -f "$ANDROID/app/build.gradle" ]; }
if [ ! -e "$ANDROID" ]; then
  command -v flutter >/dev/null 2>&1 || die "android_app/android/ is missing and 'flutter' is not on PATH, so it cannot be generated"
  TMP="$(mktemp -d "${TMPDIR:-/tmp}/nexora-android.XXXXXX")"
  trap 'rm -rf "$TMP"' EXIT
  info "android/ not found: generating the Android platform in a temporary directory (project files are not touched)"
  flutter create --no-pub --platforms=android --org com.nexora --project-name nexora "$TMP/nexora"
  [ -d "$TMP/nexora/android" ] || die "flutter create did not produce an android/ directory"
  cp -R "$TMP/nexora/android" "$ANDROID"
  rm -f "$ANDROID/local.properties"   # machine-specific; the Flutter tool recreates it on pub get / build
elif has_app_gradle; then
  info "existing android/ found: not regenerating"
else
  die "$ANDROID exists but has no app/build.gradle(.kts). Remove that directory (it is generated and git-ignored) and run this script again"
fi
has_app_gradle || die "android/app/build.gradle(.kts) is missing after generation"

# ---------------------------------------------------------------- 4. apply the overlay
info "applying NEXORA Kotlin, manifest and resources"
cp -R "$OVERLAY/app/src/main/." "$MAIN/"
for d in mdpi hdpi xhdpi xxhdpi xxxhdpi; do rm -rf "$MAIN/res/mipmap-$d"; done   # adaptive icon only (minSdk 26)
rm -f "$KOTLIN/MainActivity.kt.orig"
if [ -d "$MAIN/java" ]; then find "$MAIN/java" -name 'MainActivity.*' -delete; fi   # avoid a duplicate MainActivity if a template used java/

# ---------------------------------------------------------------- 5. patch Gradle (absolute paths)
info "patching Gradle with $PATCHER"
"$PY" "$PATCHER" "$ANDROID" || die "Gradle patch failed: see BUILD_GUIDE.md (section 'Gradle / compatibility problems')"

# ---------------------------------------------------------------- 6. optional providers
for opt in "$@"; do
  case "$opt" in
    --with-hms)
      [ -f "$OPTIONAL/hms/HmsRegistrar.kt" ] || die "missing $OPTIONAL/hms/HmsRegistrar.kt"
      cp "$OPTIONAL/hms/HmsRegistrar.kt" "$KOTLIN/"
      info "HMS overlay copied: complete the manual steps in android_app/android_overlay_optional/hms/README.md (the build WILL FAIL until the HMS SDK is added)";;
    --with-unifiedpush)
      [ -f "$OPTIONAL/unifiedpush/UpRegistrar.kt" ] || die "missing $OPTIONAL/unifiedpush/UpRegistrar.kt"
      cp "$OPTIONAL/unifiedpush/UpRegistrar.kt" "$KOTLIN/"
      info "UnifiedPush overlay copied: complete the manual steps in android_app/android_overlay_optional/unifiedpush/README.md (the build WILL FAIL until the connector is added)";;
    *) die "unknown option: $opt (supported: --with-hms, --with-unifiedpush)";;
  esac
done

# ---------------------------------------------------------------- 7. verify the final Android project
info "verifying the Android project"
APP_GRADLE="$ANDROID/app/build.gradle.kts"; [ -f "$APP_GRADLE" ] || APP_GRADLE="$ANDROID/app/build.gradle"
[ -f "$ANDROID/settings.gradle.kts" ] || [ -f "$ANDROID/settings.gradle" ] || die "android/settings.gradle(.kts) is missing"
[ -f "$ANDROID/gradle/wrapper/gradle-wrapper.properties" ] || die "android/gradle/wrapper/gradle-wrapper.properties is missing"
[ -f "$ANDROID/gradlew" ] || die "android/gradlew is missing"
[ -f "$MAIN/AndroidManifest.xml" ] || die "android manifest is missing"
for k in MainActivity NativeBridge NexoraConnection NexoraFcmService CallConnectionService CallActionReceiver CallForegroundService AudioRouter; do
  [ -f "$KOTLIN/$k.kt" ] || die "Kotlin source missing in the Android project: $KOTLIN/$k.kt"
done
grep -q 'minSdk = 26' "$APP_GRADLE"                      || die "Gradle patch not applied (minSdk = 26 missing in $APP_GRADLE)"
grep -q 'firebase-messaging' "$APP_GRADLE"               || die "Gradle patch not applied (firebase-messaging dependency missing in $APP_GRADLE)"
grep -q 'google-services.json' "$APP_GRADLE"             || die "Gradle patch not applied (conditional google-services block missing in $APP_GRADLE)"
grep -Eq 'compileSdk = (maxOf\(flutter\.compileSdkVersion, 35\)|Math\.max\(flutter\.compileSdkVersion, 35\)|3[5-9]|[4-9][0-9])' "$APP_GRADLE" || die "Gradle patch not applied (app compileSdk >= 35 missing in $APP_GRADLE)"
ROOT_GRADLE="$ANDROID/build.gradle.kts"; [ -f "$ROOT_GRADLE" ] || ROOT_GRADLE="$ANDROID/build.gradle"
{ [ -f "$ROOT_GRADLE" ] && grep -q 'NEXORA: compileSdk' "$ROOT_GRADLE"; } || die "Gradle patch not applied (plugin compileSdk override missing in android/build.gradle(.kts); flutter_webrtc would fail with 'compiled against android-31')"
grep -q 'com.nexora.nexora' "$APP_GRADLE"                || die "applicationId/namespace com.nexora.nexora not found in $APP_GRADLE (package name mismatch with the Kotlin sources)"
grep -q 'CallConnectionService' "$MAIN/AndroidManifest.xml" || die "overlay manifest was not applied"
[ -f "$MAIN/res/mipmap-anydpi-v26/ic_launcher.xml" ]     || die "adaptive launcher icon missing"
for d in mdpi hdpi xhdpi xxhdpi xxxhdpi; do [ ! -e "$MAIN/res/mipmap-$d" ] || die "legacy launcher icons were not removed: mipmap-$d"; done

# ---------------------------------------------------------------- 8. prove that existing project files were not changed
AFTER="$(snapshot)"
if [ "$BEFORE" != "$AFTER" ]; then
  echo "[overlay] files outside android/ changed:" >&2
  diff <(printf '%s\n' "$BEFORE") <(printf '%s\n' "$AFTER") >&2 || true
  die "existing project files were modified: refusing to continue"
fi
info "OK: Android project verified; no existing project file outside android/ was modified"
if [ ! -f "$ANDROID/app/google-services.json" ]; then
  info "note: android/app/google-services.json is absent: the build will work WITHOUT Firebase push (see docs/firebase.md)"
fi
