. "$PSScriptRoot\common.ps1"
foreach ($s in 'check_env.ps1', 'backend_test.ps1', 'flutter_deps.ps1', 'flutter_analyze.ps1', 'flutter_test.ps1', 'android_build.ps1') {
  Say "STEP: $s"; & "$PSScriptRoot\$s"; if ($LASTEXITCODE -ne 0) { Die "step failed: $s" } }
Ok 'all steps passed (this proves a build and the tests, not real-device behaviour)'
