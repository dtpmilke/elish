$ErrorActionPreference = 'Stop'
if ((Get-FileHash -LiteralPath (Join-Path $PSScriptRoot 'autostart-prep.ps1') -Algorithm SHA256).Hash -ne '577f60a2829c84e23a9ef92d55bc7bb3b9ffc4d36295585ecf147baca14567b6') { throw 'Prep script changed' }
$bcd = 'S:\EFI\Microsoft\Boot\BCD'
$debugEntry = '{69680f4d-d8d9-11f1-a795-000000005aad}'
$prep = Join-Path $PSScriptRoot 'autostart-prep.ps1'
$sequenceWritten = $false
try {
    $manager = & bcdedit.exe /store $bcd /enum '{bootmgr}' /v
    if ($LASTEXITCODE -ne 0 -or @($manager -match '^bootsequence\s').Count -gt 0) {
        throw 'Cannot read boot manager or BootSequence already exists'
    }
    $debug = & bcdedit.exe /store $bcd /enum $debugEntry /v
    if ($LASTEXITCODE -ne 0 -or -not ($debug -match '^debug\s+Yes\s*$')) { throw 'Debug boot entry verification failed' }
    & bcdedit.exe /store $bcd /bootsequence $debugEntry
    if ($LASTEXITCODE -ne 0) { throw 'BootSequence write failed' }
    $sequenceWritten = $true
    $manager = & bcdedit.exe /store $bcd /enum '{bootmgr}' /v
    if ($LASTEXITCODE -ne 0 -or -not ($manager -match ('^bootsequence\s+' + [regex]::Escape($debugEntry) + '\s*$'))) {
        throw 'BootSequence read-back failed'
    }
    Write-VolumeCache -DriveLetter S | Out-Null
    'BCD_SEQUENCE_VERIFIED'
    & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $prep -Arm -Reboot
    if ($LASTEXITCODE -ne 0) { throw 'FWT3 arm or restart failed' }
} catch {
    if ($sequenceWritten) {
        & bcdedit.exe /store $bcd /deletevalue '{bootmgr}' bootsequence
        if ($LASTEXITCODE -eq 0) { Write-VolumeCache -DriveLetter S | Out-Null }
    }
    throw
}
