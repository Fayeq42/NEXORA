#!/usr/bin/env bash
# Static analysis. Infos (e.g. deprecations) do not fail the run; warnings and errors do.
source "$(dirname "$0")/common.sh"; need flutter "Install Flutter (BUILD_GUIDE.md)"
cd "$APP"; flutter pub get >/dev/null; run flutter_analyze flutter analyze --no-fatal-infos
