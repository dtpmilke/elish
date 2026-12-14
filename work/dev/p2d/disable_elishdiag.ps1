New-Item -ItemType Directory -Force -Path 'C:\elish\disabled_startup' | Out-Null
$src = 'C:\ProgramData\Microsoft\Windows\Start Menu\Programs\Startup\elishdiag.bat'
if (Test-Path $src) {
    Move-Item -LiteralPath $src -Destination 'C:\elish\disabled_startup\elishdiag.bat' -Force
    'MOVED_OK'
} else {
    'ALREADY_ABSENT'
}
Get-ChildItem 'C:\ProgramData\Microsoft\Windows\Start Menu\Programs\Startup' -EA SilentlyContinue | Select-Object Name
