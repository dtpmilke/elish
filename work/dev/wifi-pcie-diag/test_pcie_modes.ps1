$ErrorActionPreference = 'Continue'
$dir = 'C:\elish\pkg\wifi_diag_out\pcie_modes'
New-Item -ItemType Directory -Force -Path $dir | Out-Null
Get-ChildItem $dir -ErrorAction SilentlyContinue | Remove-Item -Force -Recurse -ErrorAction SilentlyContinue

$runLog = Join-Path $dir 'run.log'
function Log([string]$m) {
    "$(Get-Date -Format 'HH:mm:ss.fff') $m" | Out-File $runLog -Append -Encoding utf8
}

Log "test_pcie_modes start"
$dev = Get-PnpDevice | Where-Object { $_.InstanceId -match 'PCI\\VEN_17CB&DEV_1101' } | Select-Object -First 1
if (-not $dev) {
    Log "FATAL: QCA6390 PnP device not found"
    'ERROR: no QCA6390' | Set-Content (Join-Path $dir 'DONE.txt') -Encoding ascii
    exit 1
}
$id = $dev.InstanceId

$netClass = 'HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e972-e325-11ce-bfc1-08002be10318}'
$netKey = $null
foreach ($sk in (Get-ChildItem $netClass -ErrorAction SilentlyContinue | Where-Object { $_.PSChildName -match '^\d{4}$' })) {
    $pr = Get-ItemProperty $sk.PSPath -ErrorAction SilentlyContinue
    if ($pr.MatchingDeviceId -match 'VEN_17CB&DEV_1101' -or $pr.ComponentId -match 'VEN_17CB&DEV_1101') {
        $netKey = $sk.PSPath
        break
    }
}
$pcieSvc = 'HKLM:\SYSTEM\CurrentControlSet\Services\elishpcie'
$pcieLog = Join-Path $env:SystemRoot 'elishpcie.log'
Log "Device: $id | NetKey: $netKey"

$origAspm = $null
$hasAspm = $false
if ($netKey) {
    $np = Get-ItemProperty $netKey -ErrorAction SilentlyContinue
    $hasAspm = ($null -ne $np.PSObject.Properties['ASPMValue'])
    if ($hasAspm) { $origAspm = $np.ASPMValue }
}
$origPcieMode = (Get-ItemProperty $pcieSvc -Name Mode -ErrorAction SilentlyContinue).Mode
Log "Saved origAspm=$origAspm (exists=$hasAspm), origPcieMode=$origPcieMode"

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

try {
    for ($i = 1; $i -le 19; $i++) {
        if ($i -le 3) {
            $grp = 'm1000_base'; $mVal = 0x1000
        } elseif ($i -le 11) {
            $grp = 'm1400_nol0s'; $mVal = 0x1400
            if ($i -eq 4 -and $netKey) {
                Set-ItemProperty -Path $netKey -Name ASPMValue -Value 0x48 -Type DWord
                Log "Set ASPMValue = 0x48 (72) before Cycle 4"
            }
        } else {
            $grp = 'm1800_msm_full'; $mVal = 0x1800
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
    }
}
catch {
    Log "EXCEPTION: $($_.Exception.Message)"
}
finally {
    Log "Entering finally cleanup/recovery"
    if ($netKey) {
        if ($hasAspm) {
            Set-ItemProperty -Path $netKey -Name ASPMValue -Value ([int]$origAspm) -Type DWord
        } else {
            Remove-ItemProperty -Path $netKey -Name ASPMValue -ErrorAction SilentlyContinue
        }
    }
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

$aer = New-Object System.Collections.Generic.List[string]
$aer.Add("Cycle | Group | Status | ElapsedSec | RC_lnkcap | RC_lnksta | EP_dw2_lnk | EP_AER_uncorr_corr | EP_AER_hdr | RC_AER_uncorr_corr_root | RC_extra | parf_status | rst_lnkcap")

for ($i = 1; $i -le 19; $i++) {
    $rowParts = $summaryRows[$i] -split ' \| '
    $grp = $rowParts[1]; $st = $rowParts[3]; $el = $rowParts[5]

    $rcCap = '-'; $rcSta = '-'; $epDw = '-'; $epAer = '-'; $epHdr = '-'; $rcAer = '-'; $rcEx = '-'; $pSt = '-'; $rstCap = '-'
    $m4 = Join-Path $dir "c${i}_m400.log"
    $mr = Join-Path $dir "c${i}_reset.log"
    if (Test-Path $m4) {
        foreach ($ln in (Get-Content $m4)) {
            if ($ln -match 'before parf:.*?(ltssm \S+ status \S+)') { $pSt = $Matches[1] }
            if ($ln -match 'before dbi:.*lnkcap (\S+) lnksta (\S+) dbg1 (\S+)') { $rcCap = $Matches[1]; $rcSta = "$($Matches[2])/$($Matches[3])" }
            if ($ln -match 'cap 70 id 10:\s*\S+\s+\S+\s+(\S+)\s+\S+\s+(\S+)') { $epDw = "$($Matches[1])/$($Matches[2])" }
            if ($ln -match 'ep aer@\S+:\s*uncorr (\S+) mask \S+ sev \S+ corr (\S+) cmask \S+ cap (\S+) hdr (.+)$') {
                $epAer = "u:$($Matches[1]) c:$($Matches[2]) cap:$($Matches[3])"
                $epHdr = $Matches[4].Trim()
            }
            if ($ln -match 'rc aer@\S+:\s*uncorr (\S+) mask \S+ sev \S+ corr (\S+) cmask \S+ root (\S+) src (\S+)') {
                $rcAer = "u:$($Matches[1]) c:$($Matches[2]) r:$($Matches[3]) s:$($Matches[4])"
            }
            if ($ln -match 'rc extra:\s*(.+)$') { $rcEx = $Matches[1].Trim() }
        }
    }
    if (Test-Path $mr) {
        foreach ($ln in (Get-Content $mr)) {
            if ($ln -match 'restart:.*lnkctl (\S+) lnkcap (\S+)') { $rstCap = "$($Matches[1])/$($Matches[2])" }
        }
    }
    $aer.Add("$i | $grp | $st | $el | $rcCap | $rcSta | $epDw | $epAer | $epHdr | $rcAer | $rcEx | $pSt | $rstCap")
}

$aer | Set-Content -Path (Join-Path $dir 'aer_table.txt') -Encoding utf8
Log "test_pcie_modes finished cleanly"
"DONE $(Get-Date -Format 'o')" | Set-Content -Path (Join-Path $dir 'DONE.txt') -Encoding ascii
