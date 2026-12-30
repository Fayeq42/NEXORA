. "$PSScriptRoot\common.ps1"; $missing = 0
function Chk($n, $req, $cmd, $a) { if (Get-Command $cmd -ErrorAction SilentlyContinue) { Ok "$n : $((& $cmd @a 2>&1 | Select-Object -First 1))" } elseif ($req) { Write-Host "[MISSING] $n" -ForegroundColor Red; $script:missing = 1 } else { Warn "$n not found (optional)" } }
Say 'Backend'; Chk 'python' $true (Py) @('--version'); Chk 'docker' $false 'docker' @('--version')
Say 'Android / Flutter'; Chk 'flutter' $true 'flutter' @('--version'); Chk 'java' $true 'java' @('-version'); Chk 'adb' $false 'adb' @('version')
$sdk = if ($env:ANDROID_HOME) { $env:ANDROID_HOME } else { $env:ANDROID_SDK_ROOT }
if ($sdk -and (Test-Path $sdk)) { Ok "Android SDK: $sdk" } else { Write-Host '[MISSING] ANDROID_HOME / ANDROID_SDK_ROOT' -ForegroundColor Red; $missing = 1 }
if ($missing) { Die 'environment incomplete: see BUILD_GUIDE.md' } else { Ok 'environment ready' }
