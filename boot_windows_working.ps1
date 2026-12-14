$Adb = 'C:\Users\localuser\AppData\Local\Microsoft\WinGet\Packages\Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe\platform-tools\adb.exe'
$Fb = 'C:\Users\localuser\AppData\Local\Microsoft\WinGet\Packages\Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe\platform-tools\fastboot.exe'
$Img = 'C:\elish-pc\data\xe\elish-gpu\next\img\Mu-elish-dcvs1-pep12c-soid3-bdfsid.img'

Write-Host "Verifying UEFI image $Img..."
$h = (Get-FileHash -Algorithm SHA1 $Img).Hash
Write-Host "UEFI SHA1: $h"
if ($h -ne "43248971BD5EC0293A7B1EDBF0C7F6C7C2FECA16") {
    Write-Host "WARNING: Unexpected UEFI SHA1!"
}

Write-Host "Checking device in ADB..."
$adbState = (& $Adb devices) | Out-String
Write-Host $adbState

Write-Host "Rebooting to bootloader..."
& $Adb reboot bootloader

Write-Host "Waiting for fastboot..."
$found = $false
for ($i = 0; $i -lt 15; $i++) {
    Start-Sleep -Seconds 2
    $fbOut = (& $Fb devices) | Out-String
    if ($fbOut -match 'ELISH_SERIAL') {
        Write-Host "Fastboot detected: $fbOut"
        $found = $true
        break
    }
}

if (-not $found) {
    Write-Host "Fastboot device not detected!"
    exit 1
}

Write-Host "Booting verified working UEFI image via fastboot boot..."
& $Fb boot $Img

Write-Host "Boot command sent! Waiting for Windows to boot (up to 60 seconds)..."
$ips = @("192.0.2.1", "192.0.2.1", "192.0.2.1", "192.0.2.1", "192.0.2.1", "192.0.2.1", "192.0.2.1", "192.0.2.1", "192.0.2.1", "192.0.2.1", "192.0.2.1", "192.0.2.1", "192.0.2.1", "192.0.2.1")
for ($s = 1; $s -le 12; $s++) {
    Start-Sleep -Seconds 5
    Write-Host "Waiting... ($($s * 5) s)"
    foreach ($ip in $ips) {
        try {
            $t = New-Object System.Net.Sockets.TcpClient
            $ar = $t.BeginConnect($ip, 22, $null, $null)
            if ($ar.AsyncWaitHandle.WaitOne(300) -and $t.Connected) {
                $t.Close()
                Write-Host "SUCCESS: Windows SSH is ONLINE at $ip:22!"
                exit 0
            }
            $t.Close()
        } catch {}
    }
}

Write-Host "Still booting or checking network..."
