#!/usr/bin/env bash
# Builds an APK. Usage: android_build.sh [debug|release]   (default debug)
# Environment (all optional): API_BASES=https://api.example.com,https://api2.example.net  GOOGLE_WEB_CLIENT_ID=...  HMS_APP_ID=...
source "$(dirname "$0")/common.sh"; mode="${1:-debug}"; [[ "$mode" =~ ^(debug|release)$ ]] || die "mode must be debug or release"
need flutter "Install Flutter (BUILD_GUIDE.md)"; need java "Install JDK 17+"
PY=$(pybin)
[ -d "$APP/android" ] || { say "Generating android/ with flutter create"; (cd "$APP" && flutter create --platforms=android --org com.nexora --project-name nexora .); }
say "Applying NEXORA native layer"; cp -R "$APP/android_overlay/app/src/main/." "$APP/android/app/src/main/"
rm -rf "$APP"/android/app/src/main/res/mipmap-{mdpi,hdpi,xhdpi,xxhdpi,xxxhdpi}
"$PY" "$ROOT/tools/patch_gradle.py" "$APP/android" || die "Gradle patch failed: see BUILD_GUIDE.md section 'Gradle problems'"
if [ ! -f "$APP/android/app/google-services.json" ]; then warn "android/app/google-services.json missing: building WITHOUT Firebase push (calls will ring only while the app is open). See docs/firebase.md"; fi
defs=(); [ -n "${API_BASES:-}" ] && defs+=("--dart-define=API_BASES=$API_BASES"); [ -n "${GOOGLE_WEB_CLIENT_ID:-}" ] && defs+=("--dart-define=GOOGLE_WEB_CLIENT_ID=$GOOGLE_WEB_CLIENT_ID"); [ -n "${HMS_APP_ID:-}" ] && defs+=("--dart-define=HMS_APP_ID=$HMS_APP_ID")
[ -z "${API_BASES:-}" ] && warn "API_BASES not set: the app will point at the placeholder https://api.example.com"
[ "$mode" = release ] && warn "release builds use Flutter's default (debug) signing unless you configured a keystore: see BUILD_GUIDE.md 'Release signing'"
cd "$APP"; flutter pub get >/dev/null
run "apk_$mode" flutter build apk "--$mode" "${defs[@]}"
apk="$APP/build/app/outputs/flutter-apk/app-$mode.apk"
[ -f "$apk" ] && { ok "APK: $apk ($(du -h "$apk" | cut -f1))"; (sha256sum "$apk" 2>/dev/null || shasum -a 256 "$apk") | tee "$LOGDIR/apk_$mode.sha256"; } || die "APK not produced: check build-logs/apk_$mode.log"
