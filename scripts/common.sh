#!/usr/bin/env bash
# Shared helpers for the NEXORA build scripts (Linux, macOS, WSL, Git-Bash).
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
APP="$ROOT/android_app"; BACKEND="$ROOT/backend"; LOGDIR="$ROOT/build-logs"; mkdir -p "$LOGDIR"
say()  { printf '\n\033[1;36m== %s\033[0m\n' "$*"; }
ok()   { printf '\033[32m[ok]\033[0m   %s\n' "$*"; }
warn() { printf '\033[33m[warn]\033[0m %s\n' "$*"; }
die()  { printf '\033[31m[FAIL]\033[0m %s\n' "$*" >&2; exit 1; }
need() { command -v "$1" >/dev/null 2>&1 || die "'$1' not found. $2"; }
# run <log-name> <command...>: streams output, keeps a log in build-logs/, returns the command's exit status
run()  { local n="$1"; shift; say "$n"; set +e; "$@" 2>&1 | tee "$LOGDIR/$n.log"; local rc="${PIPESTATUS[0]}"; set -e; [ "$rc" -eq 0 ] && ok "$n" || warn "$n failed (see build-logs/$n.log)"; return "$rc"; }
pybin() { command -v python3 || command -v python || die "Python 3.11+ not found"; }
