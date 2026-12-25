#!/usr/bin/env bash
source "$(dirname "$0")/common.sh"; need flutter "Install Flutter (BUILD_GUIDE.md)"
cd "$APP"; flutter pub get >/dev/null; run flutter_test flutter test
