#!/usr/bin/env bash
# Backend tests. Usage: backend_test.sh [--stdlib-only]
#   --stdlib-only : runs only the tests that need no third-party packages (no pip, no network)
#   (default)     : creates backend/.venv, installs requirements, runs the stdlib tests AND the full pytest suite
source "$(dirname "$0")/common.sh"; PY=$(pybin); cd "$BACKEND"
STD=(tests.test_stun tests.test_push_providers tests.test_reachability_tool tests.test_security_primitives tests.test_patch_gradle tests.test_smtp_check)
rc=0; run backend_stdlib_tests "$PY" -W ignore -m unittest "${STD[@]}" || rc=1
[ "${1:-}" = "--stdlib-only" ] && exit $rc
[ -d .venv ] || "$PY" -m venv .venv
# shellcheck disable=SC1091
source .venv/bin/activate 2>/dev/null || source .venv/Scripts/activate
run backend_pip_install pip install -r requirements.txt -r requirements-dev.txt || die "dependency installation failed (network? see build-logs/backend_pip_install.log)"
run backend_pytest python -m pytest -q || rc=1
exit $rc
