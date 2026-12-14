$ErrorActionPreference = "Continue"
$Adb = "$env:LOCALAPPDATA\Microsoft\WinGet\Packages\Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe\platform-tools\adb.exe"
$Fastboot = "$env:LOCALAPPDATA\Microsoft\WinGet\Packages\Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe\platform-tools\fastboot.exe"
$Img = "C:\elish-pc\data\xe\elish-gpu\next\img\Mu-elish-dcvs1-pep12c-soid3-bdfsid.img"

$hash = (Get-FileHash -Algorithm SHA1 $Img).Hash
Write-Host "UEFI SHA1: $hash"
if (-not $hash.StartsWith("43248971")) {
    throw "STOP: uefi hash mismatch"
}

# Start adb server first
& $Adb start-server 2>$null

$stateLines = (& $Adb -s ELISH_SERIAL get-state 2>$null)
$state = ($stateLines | Where-Object { $_ -match '\S' } | Select-Object -Last 1)
if ($state) { $state = $state.Trim() }
Write-Host "ADB state: $state"
if ($state -ne "device") {
    throw "STOP: tablet not in Android"
}

Write-Host "Rebooting to bootloader..."
& $Adb -s ELISH_SERIAL reboot bootloader
Start-Sleep -Seconds 8

$found = $false
for ($i = 0; $i -lt 15; $i++) {
    $fbDevs = (& $Fastboot devices 2>$null) | Out-String
    if ($fbDevs -match "ELISH_SERIAL") {
        $found = $true
        Write-Host "Found fastboot device: $fbDevs"
        break
    }
    Start-Sleep -Seconds 2
}

if (-not $found) {
    throw "STOP: no fastboot device ELISH_SERIAL"
}

Write-Host "Sending fastboot boot $Img..."
& $Fastboot -s ELISH_SERIAL boot $Img
Write-Host "BOOT_SENT at $(Get-Date -Format 'HH:mm:ss')"
