# Usage: .\scripts\backend_test.ps1 [-StdlibOnly]
param([switch]$StdlibOnly)
. "$PSScriptRoot\common.ps1"; $py = Py; Set-Location $Backend
$std = 'tests.test_stun', 'tests.test_push_providers', 'tests.test_reachability_tool', 'tests.test_security_primitives', 'tests.test_patch_gradle', 'tests.test_smtp_check'
$rc = Run-Logged 'backend_stdlib_tests' $py (@('-W', 'ignore', '-m', 'unittest') + $std); if ($StdlibOnly) { exit $rc }
if (-not (Test-Path .venv)) { & $py -m venv .venv }; & .\.venv\Scripts\Activate.ps1
if ((Run-Logged 'backend_pip_install' 'pip' @('install', '-r', 'requirements.txt', '-r', 'requirements-dev.txt')) -ne 0) { Die 'dependency installation failed' }
$rc2 = Run-Logged 'backend_pytest' 'python' @('-m', 'pytest', '-q'); exit ([Math]::Max($rc, $rc2))
