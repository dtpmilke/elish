$ErrorActionPreference = 'Stop'
if ($env:COMPUTERNAME -ne 'REDACTED') { throw 'Unexpected host' }
if ((Get-ItemPropertyValue -LiteralPath 'HKLM:\SOFTWARE\QCOM\Drivers\DxKMD\GRAPHICS' -Name EnableSystemCache) -ne 1) {
    throw 'Expected EnableSystemCache=1'
}
if (Get-Process -Name Speed -ErrorAction SilentlyContinue) { throw 'Close NFSU before editing its INI' }

$game = 'C:\Program Files (x86)\EA GAMES\Need for Speed Underground'
$exe = Join-Path $game 'Speed.exe'
if ((Get-FileHash -LiteralPath $exe).Hash -ne 'C0FAD450912952F53809A54690D235AA8B4E25B9F46650693C7CBEE1B4C074B7') {
    throw 'Unexpected game executable'
}
$ini = Join-Path $game 'scripts\NFSUnderground.WidescreenFix.ini'
$backup = "$ini.elish-window-20261204.bak"
$originalHash = '21074E7C95C247FDAADB5058E07666F18F95FDD7AB8CFFB789A1F86D58D13B8C'
$encoding = [Text.Encoding]::GetEncoding(28591)
$mode = [regex]'(?m)^([ \t]*WindowedMode[ \t]*=[ \t]*)0(?=[ \t]*(?:;|\r?$))'

function Get-WindowedBytes([string]$Path) {
    $text = $encoding.GetString([IO.File]::ReadAllBytes($Path))
    if ($mode.Matches($text).Count -ne 1) { throw 'Expected one WindowedMode = 0 setting' }
    return ,$encoding.GetBytes($mode.Replace($text, '${1}2', 1))
}

$action = '__ELISH_WINDOW_ACTION__'
switch ($action) {
    'Apply' {
        if ((Get-FileHash -LiteralPath $ini).Hash -ne $originalHash -or (Test-Path -LiteralPath $backup)) {
            throw 'Game INI or backup differs from preflight'
        }
        $temp = "$ini.$([guid]::NewGuid().ToString('N')).tmp"
        [IO.File]::WriteAllBytes($temp, (Get-WindowedBytes $ini))
        try { [IO.File]::Replace($temp, $ini, $backup) }
        finally { if (Test-Path -LiteralPath $temp) { Remove-Item -LiteralPath $temp } }
        if ((Get-FileHash -LiteralPath $backup).Hash -ne $originalHash) { throw 'Backup hash mismatch' }
        'NFSU_WINDOW_MODE=2 SHA256=' + (Get-FileHash -LiteralPath $ini).Hash
    }
    'Restore' {
        if ((Get-FileHash -LiteralPath $backup).Hash -ne $originalHash) { throw 'Backup hash mismatch' }
        $expected = [Convert]::ToBase64String((Get-WindowedBytes $backup))
        if ([Convert]::ToBase64String([IO.File]::ReadAllBytes($ini)) -ne $expected) { throw 'Live INI changed since the test' }
        $testCopy = "$ini.elish-window-20261204.tested"
        if (Test-Path -LiteralPath $testCopy) { throw 'Test copy already exists' }
        [IO.File]::Replace($backup, $ini, $testCopy)
        if ((Get-FileHash -LiteralPath $ini).Hash -ne $originalHash) { throw 'Restore hash mismatch' }
        'NFSU_WINDOW_MODE_RESTORED SHA256=' + $originalHash
    }
    default { throw 'Missing window action' }
}
