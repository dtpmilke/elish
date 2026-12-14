param(
    [string]$Img = "C:\elish-pc\data\xe\elish-gpu\next\img\Mu-elish-dcvs1-pep12c-soid3.img",
    [switch]$SkipShutdown
)

$ErrorActionPreference = "Continue"
$Adb = "$env:LOCALAPPDATA\Microsoft\WinGet\Packages\Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe\platform-tools\adb.exe"
$Fastboot = "$env:LOCALAPPDATA\Microsoft\WinGet\Packages\Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe\platform-tools\fastboot.exe"
$SshKey = "C:\elish-pc\secrets\elish_ed25519"
$CandidateIps = @("192.0.2.1")

# Verify UEFI image
if (-not (Test-Path $Img)) {
    throw "STOP: uefi image not found at $Img"
}
$hash = (Get-FileHash -Algorithm SHA1 $Img).Hash
Write-Host "UEFI SHA1: $hash ($Img)"

# 1. Trigger shutdown on Windows if reachable
if (-not $SkipShutdown) {
    Write-Host "[1/6] Sending shutdown /r /t 0 to Windows via SSH..."
    foreach ($ip in $CandidateIps) {
        try {
            & ssh -i $SshKey -o StrictHostKeyChecking=no -o ConnectTimeout=3 user@$ip "shutdown /r /t 0" 2>$null
        } catch {}
    }
}

# 2. Wait for tablet to disconnect from SSH
Write-Host "[2/6] Waiting for Windows to go offline..."
$offline = $false
for ($i = 0; $i -lt 30; $i++) {
    $anyPing = $false
    foreach ($ip in $CandidateIps) {
        if (Test-Connection -ComputerName $ip -Count 1 -Quiet -ErrorAction SilentlyContinue) {
            $anyPing = $true
            break
        }
    }
    if (-not $anyPing) {
        $offline = $true
        Write-Host "Tablet went offline at $(Get-Date -Format 'HH:mm:ss')"
        break
    }
    Start-Sleep -Seconds 1
}

# 3. Wait for Android (ADB) or Fastboot
Write-Host "[3/6] Polling for ADB or Fastboot device ELISH_SERIAL..."
& $Adb start-server 2>$null
$mode = "none"
for ($i = 0; $i -lt 60; $i++) {
    $adbState = (& $Adb -s ELISH_SERIAL get-state 2>$null) | Out-String
    if ($adbState -match "device") {
        $mode = "adb"
        Write-Host "Found device in Android (ADB) mode at $(Get-Date -Format 'HH:mm:ss')!"
        break
    }
    $fbDevs = (& $Fastboot devices 2>$null) | Out-String
    if ($fbDevs -match "ELISH_SERIAL") {
        $mode = "fastboot"
        Write-Host "Found device in Fastboot mode at $(Get-Date -Format 'HH:mm:ss')!"
        break
    }
    Start-Sleep -Seconds 2
}

if ($mode -eq "none") {
    throw "STOP: Device ELISH_SERIAL not seen in ADB or Fastboot after 120s"
}

# 4. If in Android, clear dirty bit via fsck.ntfs on sda36
if ($mode -eq "adb") {
    Write-Host "[4/6] Checking/Clearing NTFS dirty bit via Android..."
    $fsckRes = (& $Adb -s ELISH_SERIAL shell "su -c '/system/bin/fsck.ntfs -d /dev/block/sda36' || su -c '/system_ext/bin/fsck.ntfs -d /dev/block/sda36' || /system/bin/fsck.ntfs -d /dev/block/sda36" 2>&1) | Out-String
    Write-Host "fsck.ntfs output: $fsckRes"
    
    Write-Host "Rebooting to bootloader..."
    & $Adb -s ELISH_SERIAL reboot bootloader
    Start-Sleep -Seconds 8
    
    $mode = "none"
    for ($i = 0; $i -lt 25; $i++) {
        $fbDevs = (& $Fastboot devices 2>$null) | Out-String
        if ($fbDevs -match "ELISH_SERIAL") {
            $mode = "fastboot"
            Write-Host "Found fastboot device: $fbDevs"
            break
        }
        Start-Sleep -Seconds 2
    }
    if ($mode -ne "fastboot") {
        throw "STOP: Failed to reach fastboot after adb reboot bootloader"
    }
}

# 5. Boot UEFI
Write-Host "[5/6] Booting UEFI image: $Img..."
& $Fastboot -s ELISH_SERIAL boot $Img
Write-Host "Fastboot boot sent at $(Get-Date -Format 'HH:mm:ss')"

# 6. Wait for Windows SSH
Write-Host "[6/6] Waiting for Windows SSH to come online..."
$activeIp = $null
for ($i = 1; $i -le 45; $i++) {
    Start-Sleep -Seconds 3
    foreach ($ip in $CandidateIps) {
        $test = Test-NetConnection -ComputerName $ip -Port 22 -WarningAction SilentlyContinue
        if ($test.TcpTestSucceeded) {
            $who = (& ssh -i $SshKey -o StrictHostKeyChecking=no -o ConnectTimeout=3 user@$ip "whoami" 2>$null) | Out-String
            if ($who -match "user") {
                $activeIp = $ip
                Write-Host "SSH is UP on $ip! user verified at $(Get-Date -Format 'HH:mm:ss')"
                break
            }
        }
    }
    if ($activeIp) { break }
    Write-Host "Waiting for SSH... ($($i*3)s)"
}

if (-not $activeIp) {
    throw "TIMEOUT waiting for SSH on candidate IPs"
}

Write-Host "REBOOT CYCLE SUCCESSFUL on $activeIp!"
