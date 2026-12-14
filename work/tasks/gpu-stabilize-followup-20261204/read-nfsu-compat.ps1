$ErrorActionPreference = 'Stop'
if ($env:COMPUTERNAME -ne 'REDACTED') { throw 'Unexpected host' }

$game = 'C:\Program Files (x86)\EA GAMES\Need for Speed Underground'
$exe = Join-Path $game 'Speed.exe'
$ini = Join-Path $game 'scripts\NFSUnderground.WidescreenFix.ini'
$items = @('Speed.exe', 'dinput8.dll', 'd3d9.dll', 'dgVoodoo.conf',
    'scripts\NFSUnderground.WidescreenFix.asi', 'scripts\NFSUnderground.WidescreenFix.ini',
    'scripts\NFSUnderground.ExtraOptions.asi', 'scripts\NFSUnderground.ExtraOptionsSettings.ini')
foreach ($relative in $items) {
    $path = Join-Path $game $relative
    if (Test-Path -LiteralPath $path -PathType Leaf) {
        'GAME_FILE={0} SHA256={1}' -f $relative, (Get-FileHash -Algorithm SHA256 -LiteralPath $path).Hash
    } else {
        "GAME_FILE=$relative ABSENT"
    }
}
if (!(Test-Path -LiteralPath $exe -PathType Leaf) -or !(Test-Path -LiteralPath $ini -PathType Leaf)) {
    throw 'Expected NFSU installation or Widescreen Fix configuration unavailable'
}
Select-String -LiteralPath $ini -Pattern '^\s*(WindowedMode|ResX|ResY|FPSLimit|SkipIntro|SMAA|ForceAnisotropicFiltering)\s*=' |
    ForEach-Object { 'CONF ' + $_.Line.Trim() }
Get-CimInstance Win32_Process -Filter "Name='Speed.exe'" | ForEach-Object {
    'GAME_PROCESS={0} SESSION={1} SINCE={2:o} PATH={3}' -f $_.ProcessId, $_.SessionId, $_.CreationDate, $_.ExecutablePath
}
'NFSU_COMPAT_READ_OK'
