#!/usr/bin/env bash
# Reports which build tools are present. Usage: check_env.sh [--android] [--backend]   (default: both)
source "$(dirname "$0")/common.sh"
want_a=1; want_b=1; [ "${1:-}" = "--android" ] && want_b=0; [ "${1:-}" = "--backend" ] && want_a=0
missing=0; ver() { "$@" 2>&1 | head -1; }
chk() { # name required(1/0) cmd...
  local n="$1" req="$2"; shift 2
  if command -v "$1" >/dev/null 2>&1; then ok "$n: $(ver "$@")"; else [ "$req" = 1 ] && { printf '\033[31m[MISSING]\033[0m %s\n' "$n"; missing=1; } || warn "$n not found (optional)"; fi
}
if [ $want_b = 1 ]; then say "Backend"; chk python3 1 python3 --version
  PY=$(command -v python3 || true); [ -n "$PY" ] && "$PY" -c 'import sys; sys.exit(0 if sys.version_info >= (3,11) else 1)' && ok "Python >= 3.11" || { echo "[MISSING] Python 3.11 or newer"; missing=1; }
  chk docker 0 docker --version; chk openssl 0 openssl version; fi
if [ $want_a = 1 ]; then say "Android / Flutter"; chk flutter 1 flutter --version --machine; chk dart 0 dart --version; chk java 1 java -version
  if command -v java >/dev/null 2>&1; then jv=$(java -version 2>&1 | sed -n '1s/[^"]*"\([0-9]*\).*/\1/p'); [ "${jv:-0}" -ge 17 ] 2>/dev/null && ok "JDK $jv (>= 17)" || { echo "[MISSING] JDK 17 or newer (found: ${jv:-?})"; missing=1; }; fi
  SDK="${ANDROID_HOME:-${ANDROID_SDK_ROOT:-}}"; if [ -n "$SDK" ] && [ -d "$SDK" ]; then ok "Android SDK: $SDK"; else echo "[MISSING] ANDROID_HOME / ANDROID_SDK_ROOT not set (install Android Studio or the command-line tools)"; missing=1; fi
  chk adb 0 adb version; fi
[ $missing = 0 ] && ok "environment ready" || die "environment incomplete: see BUILD_GUIDE.md"
