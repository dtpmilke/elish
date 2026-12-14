$ErrorActionPreference = "Continue"
$Adb = "$env:LOCALAPPDATA\Microsoft\WinGet\Packages\Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe\platform-tools\adb.exe"
$Fastboot = "$env:LOCALAPPDATA\Microsoft\WinGet\Packages\Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe\platform-tools\fastboot.exe"
$Img = "C:\elish-pc\data\xe\elish-gpu\next\img\Mu-elish-v8g-zf0-resi14-mem0-ur20.img"

Write-Host "Target UEFI: $Img"
$hash = (Get-FileHash -Algorithm SHA1 $Img).Hash
Write-Host "UEFI SHA1: $hash"

# Check ADB state
$state = (& $Adb -s ELISH_SERIAL get-state 2>$null)
if ($state -match "device") {
    Write-Host "Rebooting Android to bootloader..."
    & $Adb -s ELISH_SERIAL reboot bootloader
    Start-Sleep -Seconds 8
}

Write-Host "Waiting for fastboot..."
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
