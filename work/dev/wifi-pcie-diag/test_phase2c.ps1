$ErrorActionPreference = 'Continue'
$dir = 'C:\elish\pkg\wifi_diag_out\phase2c'
New-Item -ItemType Directory -Force -Path $dir | Out-Null
Get-ChildItem $dir -ErrorAction SilentlyContinue | Where-Object {
    $_.Name -match '^(c\d+_|run\.log|summary\.txt|DONE\.txt)'
} | Remove-Item -Force -Recurse -ErrorAction SilentlyContinue

$runLog = Join-Path $dir 'run.log'
function Log([string]$m) {
    "$(Get-Date -Format 'HH:mm:ss.fff') $m" | Out-File $runLog -Append -Encoding utf8
}

Log "test_phase2c start"
$dev = Get-PnpDevice | Where-Object { $_.InstanceId -match 'PCI\\VEN_17CB&DEV_1101' } | Select-Object -First 1
if (-not $dev) {
    Log "FATAL: QCA6390 PnP device not found"
    'ERROR: no QCA6390' | Set-Content (Join-Path $dir 'DONE.txt') -Encoding ascii
    exit 1
}
$id = $dev.InstanceId

$pcieSvc = 'HKLM:\SYSTEM\CurrentControlSet\Services\elishpcie'
$pcieLog = Join-Path $env:SystemRoot 'elishpcie.log'
$origPcieMode = (Get-ItemProperty $pcieSvc -Name Mode -ErrorAction SilentlyContinue).Mode
Log "Device: $id | origPcieMode=$origPcieMode"

function Wait-Dev([string]$devId, [int]$sec) {
    $t0 = Get-Date
    do {
        Start-Sleep 1
        $p = Get-PnpDevice -InstanceId $devId -ErrorAction SilentlyContinue
        if ($p -and ($p.Status -eq 'OK' -or $p.Problem -eq 'CM_PROB_FAILED_START')) {
            return @{ Status = "$($p.Status)"; Problem = "$($p.Problem)"; Sec = [math]::Round(((Get-Date) - $t0).TotalSeconds, 1) }
        }
    } while (((Get-Date) - $t0).TotalSeconds -lt $sec)
    $p = Get-PnpDevice -InstanceId $devId -ErrorAction SilentlyContinue
    return @{ Status = "$($p.Status)"; Problem = "$($p.Problem)"; Sec = [math]::Round(((Get-Date) - $t0).TotalSeconds, 1) }
}

function Run-PcieMode([int]$modeVal, [string]$outPath, [int]$waitSec) {
    & sc.exe stop elishpcie 2>$null | Out-Null
    Start-Sleep -Milliseconds 400
    $n0 = if (Test-Path $pcieLog) { (Get-Content $pcieLog).Count } else { 0 }
    Set-ItemProperty -Path $pcieSvc -Name Mode -Value $modeVal -Type DWord
    & sc.exe start elishpcie 2>&1 | Out-Null
    Start-Sleep -Seconds $waitSec
    & sc.exe stop elishpcie 2>&1 | Out-Null
    Start-Sleep -Milliseconds 600
    if (Test-Path $pcieLog) {
        Get-Content $pcieLog | Select-Object -Skip $n0 | Set-Content -Path $outPath -Encoding utf8
    } else {
        "MISSING $pcieLog" | Set-Content -Path $outPath -Encoding utf8
    }
}

$summaryRows = New-Object System.Collections.Generic.List[string]
$summaryRows.Add("Cycle | Group | ModeHex | Status | Problem | ElapsedSec")
$consecPhantom = 0

try {
    for ($i = 1; $i -le 18; $i++) {
        if ($i -le 10) {
            $grp = 'm1a00_parf_sid'; $mVal = 0x1A00
        } elseif ($i -le 14) {
            $grp = 'm1200_rc_only'; $mVal = 0x1200
        } else {
            $grp = 'm1600_gen1'; $mVal = 0x1600
        }

        $mHex = '0x{0:X}' -f $mVal
        Log "=== Cycle $i ($grp, $mHex) ==="

        Disable-PnpDevice -InstanceId $id -Confirm:$false -ErrorAction SilentlyContinue | Out-Null
        Start-Sleep -Seconds 2

        Run-PcieMode $mVal (Join-Path $dir "c${i}_reset.log") 3
        Start-Sleep -Seconds 1

        Enable-PnpDevice -InstanceId $id -Confirm:$false -ErrorAction SilentlyContinue | Out-Null
        $res = Wait-Dev $id 25
        Log "Cycle $i wait: Status=$($res.Status) Problem=$($res.Problem) Elapsed=$($res.Sec)s"

        Run-PcieMode 0x400 (Join-Path $dir "c${i}_m400.log") 1

        $summaryRows.Add("$i | $grp | $mHex | $($res.Status) | $($res.Problem) | $($res.Sec)")

        if ($res.Problem -eq 'CM_PROB_PHANTOM' -or $res.Status -eq 'Unknown') {
            $consecPhantom++
            if ($consecPhantom -ge 2) {
                Log "ABORT: consecutive phantom device ($consecPhantom)"
                break
            }
        } else {
            $consecPhantom = 0
        }
    }
}
catch {
    Log "EXCEPTION: $($_.Exception.Message)"
}
finally {
    Log "Entering finally cleanup/recovery"
    if ($null -ne $origPcieMode) {
        Set-ItemProperty -Path $pcieSvc -Name Mode -Value ([int]$origPcieMode) -Type DWord
    }
    Log "Registry restored"

    Enable-PnpDevice -InstanceId $id -Confirm:$false -ErrorAction SilentlyContinue | Out-Null
    $pEnd = Wait-Dev $id 20
    Log "Post-enable check: Status=$($pEnd.Status) Problem=$($pEnd.Problem)"
    if ($pEnd.Status -ne 'OK') {
        $retryScript = Join-Path $env:SystemRoot 'elish\wifi-retry.ps1'
        if (Test-Path $retryScript) {
            Log "Invoking wifi-retry.ps1 -Now"
            & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $retryScript -Now
            Log "wifi-retry rc=$LASTEXITCODE"
        }
    }
    $tIp = Get-Date
    do {
        $ip4 = Get-NetIPAddress -AddressFamily IPv4 -ErrorAction SilentlyContinue | Where-Object { $_.IPAddress -match '^192\.168\.' }
        if ($ip4) { break }
        Start-Sleep 2
    } while (((Get-Date) - $tIp).TotalSeconds -lt 20)
    $sshScript = Join-Path $env:SystemRoot 'elish\ssh-listen.ps1'
    if (Test-Path $sshScript) {
        & powershell.exe -NoProfile -ExecutionPolicy Bypass -File $sshScript
        Log "ssh-listen rc=$LASTEXITCODE"
    }
}

$summaryRows | Set-Content -Path (Join-Path $dir 'summary.txt') -Encoding utf8
Log "test_phase2c finished cleanly"
"DONE $(Get-Date -Format 'o')" | Set-Content -Path (Join-Path $dir 'DONE.txt') -Encoding ascii
