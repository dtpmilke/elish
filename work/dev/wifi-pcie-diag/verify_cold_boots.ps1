$ErrorActionPreference = 'Continue'
$Adb = "$env:LOCALAPPDATA\Microsoft\WinGet\Packages\Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe\platform-tools\adb.exe"
$Fastboot = "$env:LOCALAPPDATA\Microsoft\WinGet\Packages\Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe\platform-tools\fastboot.exe"
$Img = 'C:\elish-pc\work\dev\wifi-pcie-diag\uefi\out\Mu-elish-dcvs1-pep12c-soid3-bdfsid.img'
$ExpectedSha1 = '43248971BD5EC0293A7B1EDBF0C7F6C7C2FECA16'
$resDir = 'C:\elish-pc\work\dev\wifi-pcie-diag\results_p3'
New-Item -ItemType Directory -Force -Path $resDir | Out-Null
$resFile = Join-Path $resDir 'cold_boot_results.txt'
$logFile = Join-Path $resDir 'verify_run.log'

function Log([string]$m) {
    $line = "$(Get-Date -Format 'HH:mm:ss') $m"
    Write-Host $line
    Add-Content -Path $logFile -Value $line -Encoding utf8
}

$imgHash = (Get-FileHash -Algorithm SHA1 $Img).Hash
if ($imgHash -ne $ExpectedSha1) { throw "UEFI SHA1 mismatch: $imgHash != $ExpectedSha1" }
Log "UEFI SHA1 verified: $imgHash"

$sshOpts = @('-i', 'C:\elish-pc\secrets\elish_ed25519', '-o', 'HostKeyAlias=192.0.2.1', '-o', 'StrictHostKeyChecking=no', '-o', 'BatchMode=yes', '-o', 'ConnectTimeout=5')

function Get-TabletIp {
    $nb = Get-NetNeighbor -AddressFamily IPv4 -ErrorAction SilentlyContinue |
        Where-Object { $_.LinkLayerAddress -match '02:00:00:00:00:00' -and $_.State -in @('Reachable','Stale','Delay','Probe') } |
        Select-Object -First 1
    if ($nb) { return $nb.IPAddress }
    return '192.0.2.1'
}

& $Adb start-server 2>$null | Out-Null

$ip = Get-TabletIp
& scp @sshOpts 'C:\elish-pc\work\dev\wifi-pcie-diag\check_boot.ps1' "user@${ip}:C:/elish/pkg/check_boot.ps1" 2>$null
$preOut = (& ssh @sshOpts "user@$ip" "powershell -NoProfile -ExecutionPolicy Bypass -File C:\elish\pkg\check_boot.ps1 -SkipLines 0" 2>$null) | Out-String
$prevTotal = 0
if ($preOut -match 'WIFI_LOG_TOTAL=(\d+)') { $prevTotal = [int]$Matches[1] }
Log "Pre-test elish-wifi.log lines=$prevTotal (IP=$ip)"

"Boot | Verdict | QCA6390 | Battery | BootToSshSec | NewWifiLogLines" | Set-Content -Path $resFile -Encoding utf8

$passCount = 0
for ($k = 1; $k -le 8; $k++) {
    Log "=== Cold Boot $k / 8 ==="
    $inFb = $false
    if ($k -eq 1) {
        $adbSt = ((& $Adb -s ELISH_SERIAL get-state 2>$null) | Out-String).Trim()
        $fbDevs = (& $Fastboot devices 2>$null) | Out-String
        if ($fbDevs -match 'ELISH_SERIAL') { $inFb = $true }
        elseif ($adbSt -ne 'device') {
            Log "Triggering Windows reboot via SSH ($ip)..."
            & ssh @sshOpts "user@$ip" "shutdown /r /t 0" 2>$null | Out-Null
            Start-Sleep -Seconds 10
        }
    } else {
        Log "Triggering Windows reboot via SSH ($ip)..."
        & ssh @sshOpts "user@$ip" "shutdown /r /t 0" 2>$null | Out-Null
        Start-Sleep -Seconds 10
    }

    if (-not $inFb) {
        $adbReady = $false
        for ($w = 0; $w -lt 38; $w++) {
            $st = ((& $Adb -s ELISH_SERIAL get-state 2>$null) | Out-String).Trim()
            if ($st -eq 'device') { $adbReady = $true; break }
            Start-Sleep -Seconds 2
        }
        if (-not $adbReady) {
            Log "FAIL: ADB ELISH_SERIAL did not appear on boot $k"
            Add-Content -Path $resFile -Value "$k | ADB_TIMEOUT | - | - | - | -" -Encoding utf8
            break
        }
        Log "ADB ready; rebooting to bootloader..."
        & $Adb -s ELISH_SERIAL reboot bootloader 2>$null
        Start-Sleep -Seconds 6
        for ($w = 0; $w -lt 18; $w++) {
            $fbDevs = (& $Fastboot devices 2>$null) | Out-String
            if ($fbDevs -match 'ELISH_SERIAL') { $inFb = $true; break }
            Start-Sleep -Seconds 2
        }
        if (-not $inFb) {
            Log "FAIL: fastboot ELISH_SERIAL did not appear on boot $k"
            Add-Content -Path $resFile -Value "$k | FASTBOOT_TIMEOUT | - | - | - | -" -Encoding utf8
            break
        }
    }

    $tBoot = Get-Date
    $fbRes = (& $Fastboot -s ELISH_SERIAL boot $Img 2>&1) | Out-String
    $fbRc = $LASTEXITCODE
    if ($fbRc -ne 0 -or ($fbRes -notmatch 'Booting\s+OKAY')) {
        Log "FAIL: fastboot boot failed rc=$fbRc out=$fbRes"
        Add-Content -Path $resFile -Value "$k | FASTBOOT_ERR | - | - | - | -" -Encoding utf8
        break
    }
    Log "BOOT_SENT (#$k); waiting 45s for Windows + SSH..."
    Start-Sleep -Seconds 45

    $sshUp = $false
    while (((Get-Date) - $tBoot).TotalSeconds -lt 125) {
        $ip = Get-TabletIp
        $probe = (& ssh @sshOpts "user@$ip" "echo UP" 2>$null) | Out-String
        if ($LASTEXITCODE -eq 0 -and $probe -match 'UP') { $sshUp = $true; break }
        Start-Sleep -Seconds 5
    }
    $bootSec = [math]::Round(((Get-Date) - $tBoot).TotalSeconds, 1)
    if (-not $sshUp) {
        Log "FAIL: SSH timeout after ${bootSec}s on boot $k"
        Add-Content -Path $resFile -Value "$k | SSH_TIMEOUT | - | - | $bootSec | -" -Encoding utf8
        break
    }
    Log "SSH UP at ${bootSec}s ($ip)"

    # Ensure check_boot.ps1 exists and wait up to 35s for \elish\WiFiRetry to append this boot's lines
    & scp @sshOpts 'C:\elish-pc\work\dev\wifi-pcie-diag\check_boot.ps1' "user@${ip}:C:/elish/pkg/check_boot.ps1" 2>$null
    $newTotal = $prevTotal
    $wlogs = @()
    $qca = '-'; $bat = '-'
    $tChk = Get-Date
    do {
        $chkOut = (& ssh @sshOpts "user@$ip" "powershell -NoProfile -ExecutionPolicy Bypass -File C:\elish\pkg\check_boot.ps1 -SkipLines $prevTotal" 2>$null)
        $curTotal = $prevTotal
        $curLogs = @()
        foreach ($ln in $chkOut) {
            if ($ln -match '^WIFI_LOG_TOTAL=(\d+)$') { $curTotal = [int]$Matches[1] }
            elseif ($ln -match '^WLOG:\s*(.+)$') { $curLogs += $Matches[1].Trim() }
            elseif ($ln -match '^QCA=(.+)$') { $qca = $Matches[1].Trim() }
            elseif ($ln -match '^BAT=(.+)$') { $bat = $Matches[1].Trim() }
        }
        $joined = ($curLogs -join ' ; ')
        if ($curTotal -gt $prevTotal -and $joined -match 'start: ' -and ($joined -match 'wifi up' -or $joined -match 'Error')) {
            $newTotal = $curTotal
            $wlogs = $curLogs
            break
        }
        if (((Get-Date) - $tChk).TotalSeconds -ge 35) {
            $newTotal = $curTotal
            $wlogs = $curLogs
            break
        }
        Start-Sleep -Seconds 3
    } while ($true)
    $prevTotal = $newTotal
    $wJoined = ($wlogs -join ' ; ')
    if ($wJoined -match 'start: OK CM_PROB_NONE' -and $wJoined -notmatch 'try \d+:|start: Error') {
        $verdict = 'FIRST_TRY_OK'
        $passCount++
    } elseif ($wJoined -match 'try \d+:') {
        $verdict = 'RETRIED'
    } else {
        $verdict = 'FAIL'
    }

    Log "Boot $k result: $verdict | QCA=$qca | BAT=$bat | ${bootSec}s | $wJoined"
    Add-Content -Path $resFile -Value "$k | $verdict | $qca | $bat | $bootSec | $wJoined" -Encoding utf8

    if ($k -eq 1 -or $verdict -ne 'FIRST_TRY_OK') {
        Log "Capturing Mode 0x400 hardware readout and restoring original elishpcie.sys..."
        & ssh @sshOpts "user@$ip" "powershell -NoProfile -ExecutionPolicy Bypass -File C:\elish\pkg\deploy_p2c.ps1" 2>&1 | ForEach-Object { Log "  deploy: $_" }
        $m400Dst = if ($k -eq 1) { Join-Path $resDir 'boot1_m400.log' } else { Join-Path $resDir "boot${k}_fail_m400.log" }
        & scp @sshOpts "user@${ip}:C:/elish/pkg/wifi_diag_out/phase2c/pre_m400.log" $m400Dst 2>$null
        & ssh @sshOpts "user@$ip" "powershell -NoProfile -ExecutionPolicy Bypass -File C:\elish\pkg\restore_phase2c.ps1" 2>&1 | ForEach-Object { Log "  restore: $_" }
        if ($k -eq 1) {
            (& ping -n 10 $ip) | Set-Content (Join-Path $resDir 'boot1_ping.txt') -Encoding utf8
        }
    }
    if ($verdict -ne 'FIRST_TRY_OK') {
        Log "Stopping cold boot loop early because Boot $k verdict was $verdict"
        break
    }
}

Log "DONE_COLD_BOOTS: passCount=$passCount / 8"
Add-Content -Path $resFile -Value "SUMMARY: passCount=$passCount / 8" -Encoding utf8
