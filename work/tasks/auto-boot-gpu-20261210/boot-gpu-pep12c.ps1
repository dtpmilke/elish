param(
    [ValidateRange(10, 600)]
    [int]$FastbootTimeoutSeconds = 120,
    [switch]$CheckOnly
)

$ErrorActionPreference = 'Stop'
$serial = 'ELISH_SERIAL'
$root = (Resolve-Path -LiteralPath (Join-Path $PSScriptRoot '../../..')).Path
$platform = Join-Path $env:LOCALAPPDATA 'Microsoft/WinGet/Packages/Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe/platform-tools'
$adb = Join-Path $platform 'adb.exe'
$fastboot = Join-Path $platform 'fastboot.exe'
$image = Join-Path $root 'data/xe/elish-gpu/next/img/Mu-elish-dcvs1-pep12c-soid3.img'
$expectedSha256 = 'E190C0B04D2E3BB0C018101F1501B7BA5D63126AE0E14AA3CF391AE6FAB77FDF'

foreach ($file in @($adb, $fastboot, $image)) {
    if (-not (Test-Path -LiteralPath $file -PathType Leaf)) {
        throw "Missing required file: $file"
    }
}

$actualSha256 = (Get-FileHash -LiteralPath $image -Algorithm SHA256).Hash
if ($actualSha256 -ne $expectedSha256) {
    throw "STOP: GPU UEFI SHA-256 mismatch: $actualSha256"
}
Write-Output "UEFI_SHA256_OK=$actualSha256"
if ($CheckOnly) { return }

$state = (& $adb -s $serial get-state 2>&1 | Where-Object { $_ -match '\S' } | Select-Object -Last 1).Trim()
if ($state -ne 'device') {
    throw "STOP: expected Android device $serial, got '$state'"
}
Write-Output "ANDROID_READY=$serial"

& $adb -s $serial reboot bootloader
if ($LASTEXITCODE -ne 0) { throw 'ADB reboot bootloader failed.' }

$deadline = [Diagnostics.Stopwatch]::StartNew()
$found = $false
while ($deadline.Elapsed.TotalSeconds -lt $FastbootTimeoutSeconds) {
    $devices = (& $fastboot devices 2>&1) -join "`n"
    if ($devices -match ('(?m)^' + [regex]::Escape($serial) + '\s+fastboot\s*$')) {
        $found = $true
        break
    }
    Start-Sleep -Milliseconds 750
}
if (-not $found) { throw "STOP: fastboot device $serial not found within timeout." }
Write-Output "FASTBOOT_READY=$serial"

& $fastboot -s $serial boot $image
if ($LASTEXITCODE -ne 0) { throw 'Temporary fastboot boot failed.' }
Write-Output "BOOT_SENT=$serial"
