#!/usr/bin/env bash
source "$(dirname "$0")/common.sh"; need flutter "Install Flutter (BUILD_GUIDE.md)"
cd "$APP"; run flutter_pub_get flutter pub get
