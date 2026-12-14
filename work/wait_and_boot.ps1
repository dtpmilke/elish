$Adb = 'C:\Users\localuser\AppData\Local\Microsoft\WinGet\Packages\Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe\platform-tools\adb.exe'
$Fb = 'C:\Users\localuser\AppData\Local\Microsoft\WinGet\Packages\Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe\platform-tools\fastboot.exe'
$Img = 'C:\elish-pc\data\xe\elish-gpu\next\img\Mu-elish-dcvs1-pep12c-soid3.img'

Write-Host "Waiting for ELISH_SERIAL in Fastboot or ADB (up to 60s)..."
$mode = $null
for ($i = 0; $i -lt 30; $i++) {
    $fbOut = (& $Fb devices) | Out-String
    if ($fbOut -match 'ELISH_SERIAL') { $mode = 'fastboot'; break }
    $abOut = (& $Adb devices) | Out-String
    if ($abOut -match 'ELISH_SERIAL\s+device') { $mode = 'adb'; break }
    Start-Sleep -Seconds 2
}

if (-not $mode) {
    Write-Host "TIMEOUT: tablet did not appear in Fastboot or ADB (may need PWR 10-15s hard reset)."
    exit 1
}

Write-Host "Detected tablet in $mode!"
if ($mode -eq 'adb') {
    & $Adb -s ELISH_SERIAL reboot bootloader
    for ($i = 0; $i -lt 15; $i++) {
        Start-Sleep -Seconds 2
        if (((& $Fb devices) | Out-String) -match 'ELISH_SERIAL') { break }
    }
}

Write-Host "Booting $Img..."
& $Fb -s ELISH_SERIAL boot $Img
if ($LASTEXITCODE -ne 0) { exit 1 }

Write-Host "Waiting for Windows SSH (up to 65s)..."
for ($s = 1; $s -le 13; $s++) {
    Start-Sleep -Seconds 5
    foreach ($ip in @("192.0.2.1", "192.0.2.1", "192.0.2.1")) {
        try {
            $t = New-Object System.Net.Sockets.TcpClient
            $ar = $t.BeginConnect($ip, 22, $null, $null)
            if ($ar.AsyncWaitHandle.WaitOne(300) -and $t.Connected) {
                $t.Close()
                Write-Host "SSH_ONLINE=$ip"
                exit 0
            }
            $t.Close()
        } catch {}
    }
}
Write-Host "SSH_TIMEOUT"
