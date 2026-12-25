# Usage: .\scripts\android_build.ps1 [-Mode debug|release]   Environment (optional): API_BASES, GOOGLE_WEB_CLIENT_ID, HMS_APP_ID
param([ValidateSet('debug', 'release')][string]$Mode = 'debug')
. "$PSScriptRoot\common.ps1"; Need flutter 'Install Flutter (BUILD_GUIDE.md)'; Need java 'Install JDK 17+'; $py = Py
if (-not (Test-Path "$App\android")) { Say 'Generating android\ with flutter create'; Push-Location $App; flutter create --platforms=android --org com.nexora --project-name nexora .; Pop-Location }
Say 'Applying NEXORA native layer'; Copy-Item -Recurse -Force "$App\android_overlay\app\src\main\*" "$App\android\app\src\main\"
Get-ChildItem "$App\android\app\src\main\res" -Directory -Filter 'mipmap-*dpi' | Where-Object { $_.Name -ne 'mipmap-anydpi-v26' } | Remove-Item -Recurse -Force
& $py "$Root\tools\patch_gradle.py" "$App\android"; if ($LASTEXITCODE -ne 0) { Die "Gradle patch failed: see BUILD_GUIDE.md 'Gradle problems'" }
if (-not (Test-Path "$App\android\app\google-services.json")) { Warn 'google-services.json missing: building WITHOUT Firebase push (docs\firebase.md)' }
$defs = @(); if ($env:API_BASES) { $defs += "--dart-define=API_BASES=$($env:API_BASES)" } else { Warn 'API_BASES not set: placeholder https://api.example.com' }
if ($env:GOOGLE_WEB_CLIENT_ID) { $defs += "--dart-define=GOOGLE_WEB_CLIENT_ID=$($env:GOOGLE_WEB_CLIENT_ID)" }; if ($env:HMS_APP_ID) { $defs += "--dart-define=HMS_APP_ID=$($env:HMS_APP_ID)" }
Set-Location $App; flutter pub get | Out-Null; $rc = Run-Logged "apk_$Mode" 'flutter' (@('build', 'apk', "--$Mode") + $defs)
$apk = "$App\build\app\outputs\flutter-apk\app-$Mode.apk"
if (Test-Path $apk) { Ok "APK: $apk"; Get-FileHash $apk -Algorithm SHA256 | Format-List } else { Die "APK not produced: see build-logs\apk_$Mode.log" }; exit $rc
