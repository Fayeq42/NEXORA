#!/usr/bin/env bash
# Full pipeline: environment check -> backend tests -> Flutter deps/analyze/tests -> debug APK. Stops at the first failure.
source "$(dirname "$0")/common.sh"; d="$(dirname "$0")"
for step in "check_env.sh" "backend_test.sh" "flutter_deps.sh" "flutter_analyze.sh" "flutter_test.sh" "android_build.sh debug"; do
  say "STEP: $step"; script="${step%% *}"; args=""; [ "$step" != "$script" ] && args="${step#* }"
  bash "$d/$script" $args || die "step failed: $step"
done; ok "all steps passed (this proves a build and the tests, not real-device behaviour)"
