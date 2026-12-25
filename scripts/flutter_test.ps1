. "$PSScriptRoot\common.ps1"; Need flutter 'Install Flutter (BUILD_GUIDE.md)'; Set-Location $App; flutter pub get | Out-Null; exit (Run-Logged 'flutter_test' 'flutter' @('test'))
