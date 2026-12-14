$ErrorActionPreference = 'Continue'
$dir = 'C:\elish\pkg\wifi_diag_out\aspm_test'
New-Item -ItemType Directory -Force -Path $dir | Out-Null
Get-ChildItem $dir -ErrorAction SilentlyContinue | Remove-Item -Force -Recurse -ErrorAction SilentlyContinue

$runLog = Join-Path $dir 'run.log'
function Log([string]$m) {
    "$(Get-Date -Format 'HH:mm:ss.fff') $m" | Out-File $runLog -Append -Encoding utf8
}

Log "test_aspm_etw start"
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
$svcParams = 'HKLM:\SYSTEM\CurrentControlSet\Services\qcwlan\Parameters'
$pcieSvc = 'HKLM:\SYSTEM\CurrentControlSet\Services\elishpcie'
$pcieLog = Join-Path $env:SystemRoot 'elishpcie.log'
Log "Device: $id | NetKey: $netKey"

$savedDbg = @{}
foreach ($k in @($netKey, $svcParams)) {
    if ($k -and (Test-Path $k)) {
        $p = Get-ItemProperty $k -ErrorAction SilentlyContinue
        $hasLvl = ($null -ne $p.PSObject.Properties['MPGlobalDebugLevel'])
        $lvlVal = if ($hasLvl) { $p.MPGlobalDebugLevel } else { $null }
        $savedDbg[$k] = @{ hasLvl = $hasLvl; lvl = $lvlVal }
    }
}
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
    Start-Sleep -Milliseconds 500
    $n0 = if (Test-Path $pcieLog) { (Get-Content $pcieLog).Count } else { 0 }
    Set-ItemProperty -Path $pcieSvc -Name Mode -Value $modeVal -Type DWord
    & sc.exe start elishpcie 2>&1 | Out-Null
    Start-Sleep -Seconds $waitSec
    & sc.exe stop elishpcie 2>&1 | Out-Null
    Start-Sleep -Seconds 1
    if (Test-Path $pcieLog) {
        Get-Content $pcieLog | Select-Object -Skip $n0 | Set-Content -Path $outPath -Encoding utf8
    } else {
        "MISSING $pcieLog" | Set-Content -Path $outPath -Encoding utf8
    }
}

$summaryRows = New-Object System.Collections.Generic.List[string]
$summaryRows.Add("Cycle | Group | Status | Problem | ElapsedSec | EtlBytes")

try {
    foreach ($k in $savedDbg.Keys) {
        Set-ItemProperty -Path $k -Name MPGlobalDebugLevel -Value 7 -Type DWord
    }
    Log "Set MPGlobalDebugLevel=7"

    for ($i = 1; $i -le 13; $i++) {
        if ($i -eq 4 -and $netKey) {
            Set-ItemProperty -Path $netKey -Name ASPMValue -Value 0x48 -Type DWord
            Log "Set ASPMValue = 0x48 (72) before Cycle 4"
        }
        $grp = if ($i -le 3) { 'base_m1000' } else { 'aspm_off_m1000' }
        $etlPath = Join-Path $dir "c$i.etl"
        Log "=== Cycle $i ($grp) ==="

        & logman.exe stop qcwdiag -ets 2>$null | Out-Null
        $lmOut = & logman.exe start qcwdiag -p "{bb6f5b93-635c-47be-816f-e895e77064a8}" 0xffffffffffffffff 0xff -o $etlPath -bs 1024 -nb 16 64 -ets 2>&1 | Out-String
        Log "logman start: $($lmOut.Trim())"

        Disable-PnpDevice -InstanceId $id -Confirm:$false -ErrorAction SilentlyContinue | Out-Null
        Start-Sleep -Seconds 2

        Run-PcieMode 0x1000 (Join-Path $dir "c${i}_m1000.log") 3
        if ($grp -eq 'aspm_off_m1000') {
            Run-PcieMode 0x800 (Join-Path $dir "c${i}_m800.log") 1
        } else {
            Start-Sleep -Seconds 1
        }

        Enable-PnpDevice -InstanceId $id -Confirm:$false -ErrorAction SilentlyContinue | Out-Null
        $res = Wait-Dev $id 25
        Log "Cycle $i wait: Status=$($res.Status) Problem=$($res.Problem) Elapsed=$($res.Sec)s"

        $lmStop = & logman.exe stop qcwdiag -ets 2>&1 | Out-String
        Log "logman stop: $($lmStop.Trim())"

        Run-PcieMode 0x400 (Join-Path $dir "c${i}_m400.log") 1

        $etlSize = if (Test-Path $etlPath) { (Get-Item $etlPath).Length } else { 0 }
        $summaryRows.Add("$i | $grp | $($res.Status) | $($res.Problem) | $($res.Sec) | $etlSize")
    }
}
catch {
    Log "EXCEPTION: $($_.Exception.Message)"
}
finally {
    Log "Entering finally cleanup/recovery"
    & logman.exe stop qcwdiag -ets 2>$null | Out-Null

    if ($netKey) {
        if ($hasAspm) {
            Set-ItemProperty -Path $netKey -Name ASPMValue -Value ([int]$origAspm) -Type DWord
        } else {
            Remove-ItemProperty -Path $netKey -Name ASPMValue -ErrorAction SilentlyContinue
        }
    }
    foreach ($k in $savedDbg.Keys) {
        $orig = $savedDbg[$k]
        if ($orig.hasLvl) {
            Set-ItemProperty -Path $k -Name MPGlobalDebugLevel -Value ([int]$orig.lvl) -Type DWord
        } else {
            Remove-ItemProperty -Path $k -Name MPGlobalDebugLevel -ErrorAction SilentlyContinue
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

$grepPat = 'MHIInit|MHISetWlaon|BHIAlloc|MHIDownloadSBL|ERROR_|SeqNum|pci_configure_L1ss|pci_L1ss|ASPM|PARF_LTSSM|FWFileName|MemoryPatch|DmaAddress|EXEC_ENV|fw_version|Fail|fail|System Error|Target Failure'
$parsed = New-Object System.Collections.Generic.List[string]
$parsed.Add("Cycle | Group | Status | TotalETWEvents | Seg0_Aligned | SeqNum | BHI_ms | ERRCODE | DBG1 | DBG2 | DBG3 | L0L1_Cfg | m800_after | parf_ltssm_status | RC_lnksta_dbg1 | EP_DEVSTA_LNKCTL")

for ($i = 1; $i -le 13; $i++) {
    $grp = if ($i -le 3) { 'base_m1000' } else { 'aspm_off_m1000' }
    $etl = Join-Path $dir "c$i.etl"
    $filtOut = Join-Path $dir "c${i}_filtered.txt"
    $m400 = Join-Path $dir "c${i}_m400.log"
    $m800 = Join-Path $dir "c${i}_m800.log"

    $totEv = '0'; $segA = '-'; $seq = '-'; $bhiMs = '-'; $err = '-'; $dbg1 = '-'; $dbg2 = '-'; $dbg3 = '-'; $l0l1 = '-'
    if ((Test-Path $etl) -and ((Get-Item $etl).Length -gt 0)) {
        & powershell.exe -NoProfile -ExecutionPolicy Bypass -File 'C:\qcw\etwgrep.ps1' $etl $grepPat 150 | Set-Content -Path $filtOut -Encoding utf8
        $fFirst = Get-Content $filtOut -TotalCount 1 -ErrorAction SilentlyContinue
        if ($fFirst -match '^total:\s*(\d+)') { $totEv = $Matches[1] }
        $txtPath = "$etl.txt"
        if (Test-Path $txtPath) {
            $txtLines = Get-Content $txtPath
            $tStart = $null; $tExit = $null
            foreach ($ln in $txtLines) {
                if ($ln -match 'BHIAllocBHIeXferFwTable: Seg-0 .*aligned:(\S+)') { $segA = $Matches[1] }
                if ($ln -match 'MHIDownloadSBL: start of BHI programming' -and $ln -match '^(\d\d:\d\d:\d\d\.\d{3})') {
                    $tStart = [datetime]::ParseExact($Matches[1], 'HH:mm:ss.fff', $null)
                }
                if ($ln -match 'MHIDownloadSBL: SeqNum = (\S+)') { $seq = $Matches[1] }
                if ($ln -match 'MHIDownloadSBL: reg-ERROR_CODE value-(\S+)') { $err = $Matches[1] }
                if ($ln -match 'MHIDownloadSBL: reg-ERROR_DBG1 value-(\S+)') { $dbg1 = $Matches[1] }
                if ($ln -match 'MHIDownloadSBL: reg-ERROR_DBG2 value-(\S+)') { $dbg2 = $Matches[1] }
                if ($ln -match 'MHIDownloadSBL: reg-ERROR_DBG3 value-(\S+)') { $dbg3 = $Matches[1] }
                if ($ln -match 'MHIDownloadSBL: exit' -and $ln -match '^(\d\d:\d\d:\d\d\.\d{3})') {
                    $tExit = [datetime]::ParseExact($Matches[1], 'HH:mm:ss.fff', $null)
                }
                if ($ln -match 'PCIE Power Management L0L1 Setting.*value:(\S+),\s*new value:(\S+)') {
                    $l0l1 = "$($Matches[1])->$($Matches[2])"
                }
            }
            if ($tStart -and $tExit) {
                $bhiMs = [math]::Round(($tExit - $tStart).TotalMilliseconds, 0)
            }
        }
    }

    $m800Info = '-'
    if (Test-Path $m800) {
        foreach ($ln in (Get-Content $m800)) {
            if ($ln -match 'after: ep lnkctl (\S+) l1ss@\S+ cap \S+ ctl1 (\S+).*rc lnkctl (\S+) l1ss@\S+ cap \S+ ctl1 (\S+)') {
                $m800Info = "ep:$($Matches[1])/l1:$($Matches[2]) rc:$($Matches[3])/l1:$($Matches[4])"
            }
        }
    }

    $parfInfo = '-'; $rcInfo = '-'; $epInfo = '-'
    if (Test-Path $m400) {
        foreach ($ln in (Get-Content $m400)) {
            if ($ln -match 'before parf:.*?(ltssm \S+ status \S+)') { $parfInfo = $Matches[1] }
            if ($ln -match 'before dbi:.*?(lnksta \S+ dbg1 \S+)') { $rcInfo = $Matches[1] }
            if ($ln -match 'cap 70 id 10:\s*\S+\s+\S+\s+(\S+)\s+\S+\s+(\S+)') { $epInfo = "dw2:$($Matches[1])/lnk:$($Matches[2])" }
        }
    }

    $rowSum = $summaryRows[$i] -split ' \| '
    $stCol = if ($rowSum.Count -ge 3) { $rowSum[2] } else { '?' }
    $parsed.Add("$i | $grp | $stCol | $totEv | $segA | $seq | $bhiMs | $err | $dbg1 | $dbg2 | $dbg3 | $l0l1 | $m800Info | $parfInfo | $rcInfo | $epInfo")
}

$parsed | Set-Content -Path (Join-Path $dir 'parsed_table.txt') -Encoding utf8
Log "test_aspm_etw finished cleanly"
"DONE $(Get-Date -Format 'o')" | Set-Content -Path (Join-Path $dir 'DONE.txt') -Encoding ascii
