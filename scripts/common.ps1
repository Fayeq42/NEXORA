# Shared helpers for NEXORA PowerShell scripts (Windows PowerShell 5.1 or PowerShell 7). Run from any directory.
$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot; $App = Join-Path $Root 'android_app'; $Backend = Join-Path $Root 'backend'
$LogDir = Join-Path $Root 'build-logs'; New-Item -ItemType Directory -Force $LogDir | Out-Null
function Say($m)  { Write-Host "`n== $m" -ForegroundColor Cyan }
function Ok($m)   { Write-Host "[ok]   $m" -ForegroundColor Green }
function Warn($m) { Write-Host "[warn] $m" -ForegroundColor Yellow }
function Die($m)  { Write-Host "[FAIL] $m" -ForegroundColor Red; exit 1 }
function Need($cmd, $hint) { if (-not (Get-Command $cmd -ErrorAction SilentlyContinue)) { Die "'$cmd' not found. $hint" } }
function Py { foreach ($c in 'python', 'py') { if (Get-Command $c -ErrorAction SilentlyContinue) { return $c } }; Die 'Python 3.11+ not found' }
# Run-Logged <name> <exe> <args...>: streams output, writes build-logs\<name>.log, returns the exit code
function Run-Logged($name, $exe, [string[]]$arguments) {
  Say $name; & $exe @arguments 2>&1 | Tee-Object -FilePath (Join-Path $LogDir "$name.log"); $rc = $LASTEXITCODE
  if ($rc -eq 0) { Ok $name } else { Warn "$name failed (see build-logs\$name.log)" }; return $rc
}
