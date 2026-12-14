$ErrorActionPreference = 'Continue'
$Adb = "$env:LOCALAPPDATA\Microsoft\WinGet\Packages\Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe\platform-tools\adb.exe"

Write-Host "Sending shutdown /r /t 0 to tablet..."
ssh -i C:\elish-pc\secrets\elish_ed25519 -o StrictHostKeyChecking=no user@192.0.2.1 "shutdown /r /t 0"

Write-Host "Waiting for device ELISH_SERIAL via ADB..."
& $Adb -s ELISH_SERIAL wait-for-device

Write-Host "ADB detected! Starting boot-pep12c.ps1..."
powershell -NoProfile -ExecutionPolicy Bypass -File C:\elish-pc\tools\boot\boot-pep12c.ps1

Write-Host "Waiting for Windows network (192.0.2.1)..."
$deadline = [DateTime]::Now.AddSeconds(120)
$online = $false
while ([DateTime]::Now -lt $deadline) {
    Start-Sleep -Seconds 3
    if (Test-Connection -ComputerName 192.0.2.1 -Count 1 -Quiet) {
        $online = $true
        break
    }
}

if (-not $online) {
    Write-Error "Tablet did not come online within 120s"
    exit 1
}

Write-Host "Ping succeeded! Waiting for SSH daemon..."
for ($i = 0; $i -lt 10; $i++) {
    Start-Sleep -Seconds 2
    $out = ssh -i C:\elish-pc\secrets\elish_ed25519 -o StrictHostKeyChecking=no -o ConnectTimeout=3 user@192.0.2.1 "hostname" 2>$null
    if ($out) {
        Write-Host "SSH is ready! Hostname: $out"
        exit 0
    }
}
Write-Error "SSH did not respond in time"
exit 1
