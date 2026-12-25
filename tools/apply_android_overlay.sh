#!/usr/bin/env bash
# Generate android_app/android/ with flutter create and apply the NEXORA native layer.
set -Eeuo pipefail

# Resolve paths BEFORE changing directories. This script is commonly invoked
# from the repository root by CI, so relative paths based on $0 are unsafe.
SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd -- "$SCRIPT_DIR/.." && pwd)"
APP_DIR="$ROOT_DIR/android_app"

if [[ ! -f "$APP_DIR/pubspec.yaml" ]]; then
  echo "ERROR: Flutter project not found at $APP_DIR (pubspec.yaml missing)." >&2
  exit 1
fi
if [[ ! -d "$APP_DIR/android_overlay/app/src/main" ]]; then
  echo "ERROR: NEXORA Android overlay not found under $APP_DIR/android_overlay/app/src/main." >&2
  exit 1
fi
if [[ ! -f "$SCRIPT_DIR/patch_gradle.py" ]]; then
  echo "ERROR: Gradle patcher not found at $SCRIPT_DIR/patch_gradle.py." >&2
  exit 1
fi

cd "$APP_DIR"
if [[ ! -d android ]]; then
  echo "Android project not found; generating it with flutter create..."
  flutter create --platforms=android --org com.nexora --project-name nexora .
fi

cp -R android_overlay/app/src/main/. android/app/src/main/
# The overlay supplies adaptive icons; remove Flutter's legacy density icons.
rm -rf android/app/src/main/res/mipmap-mdpi \
       android/app/src/main/res/mipmap-hdpi \
       android/app/src/main/res/mipmap-xhdpi \
       android/app/src/main/res/mipmap-xxhdpi \
       android/app/src/main/res/mipmap-xxxhdpi
rm -f android/app/src/main/kotlin/com/nexora/nexora/MainActivity.kt.orig

python3 "$SCRIPT_DIR/patch_gradle.py" "$APP_DIR/android"

for option in "$@"; do
  case "$option" in
    --with-hms)
      cp android_overlay_optional/hms/HmsRegistrar.kt android/app/src/main/kotlin/com/nexora/nexora/
      echo "HMS overlay copied; follow android_overlay_optional/hms/README.md before building."
      ;;
    --with-unifiedpush)
      cp android_overlay_optional/unifiedpush/UpRegistrar.kt android/app/src/main/kotlin/com/nexora/nexora/
      echo "UnifiedPush overlay copied; follow android_overlay_optional/unifiedpush/README.md before building."
      ;;
    *)
      echo "ERROR: Unknown option: $option" >&2
      exit 2
      ;;
  esac
done

echo "Overlay applied."
echo "Application ID should be com.nexora.nexora."
if [[ ! -f android/app/google-services.json ]]; then
  echo "NOTE: google-services.json is absent; the APK can compile without FCM configuration, but push notifications will not work."
fi
