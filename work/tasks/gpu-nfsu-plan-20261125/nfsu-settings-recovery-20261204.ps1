$ErrorActionPreference='Stop'
if ($env:COMPUTERNAME -ne 'REDACTED') { throw 'Unexpected host' }
$dir='C:\Program Files (x86)\EA GAMES\Need for Speed Underground'
Get-ChildItem -LiteralPath (Join-Path $dir scripts) -Filter '*WidescreenFix.ini' -File | ForEach-Object {
    "INI=$($_.FullName) SHA256=$((Get-FileHash -LiteralPath $_.FullName).Hash)"
    Select-String -LiteralPath $_.FullName -Pattern '^\s*(WindowedMode|FPSLimit|ResX|ResY)\s*=' | ForEach-Object {$_.Line}
}
Get-Process -Name Speed -ErrorAction SilentlyContinue | Select-Object Name,Id,SessionId
'GAME_SETTINGS_READ_OK'
