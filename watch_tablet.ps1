$Adb = 'C:\Users\localuser\AppData\Local\Microsoft\WinGet\Packages\Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe\platform-tools\adb.exe'
$Fb = 'C:\Users\localuser\AppData\Local\Microsoft\WinGet\Packages\Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe\platform-tools\fastboot.exe'

Write-Host "Checking tablet status..."
$targetIp = "192.0.2.1"

for ($i = 0; $i -lt 15; $i++) {
    # Check SSH port 22 on 206
    try {
        $t = New-Object System.Net.Sockets.TcpClient
        $ar = $t.BeginConnect($targetIp, 22, $null, $null)
        $w = $ar.AsyncWaitHandle.WaitOne(300)
        if ($w -and $t.Connected) {
            $t.Close()
            Write-Host "STATUS: WINDOWS_ONLINE ($targetIp:22)"
            exit 0
        }
        $t.Close()
    } catch {}

    # Check ADB
    $adbLines = (& $Adb devices)
    foreach ($line in $adbLines) {
        if ($line -match '^([a-zA-Z0-9]+)\s+device$') {
            Write-Host "STATUS: ANDROID_DETECTED ($($matches[1]))"
            exit 0
        }
    }

    # Check Fastboot
    $fbLines = (& $Fb devices)
    foreach ($line in $fbLines) {
        if ($line -match '^([a-zA-Z0-9]+)\s+fastboot$') {
            Write-Host "STATUS: FASTBOOT_DETECTED ($($matches[1]))"
            exit 0
        }
    }

    Start-Sleep -Seconds 2
}

Write-Host "STATUS: STILL_BOOTING_OR_SILENT"
