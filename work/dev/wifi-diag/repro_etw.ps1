$ErrorActionPreference = 'Continue'
$dir = 'C:\elish\pkg\wifi_diag_out\repro'
New-Item -ItemType Directory -Force -Path $dir | Out-Null
Get-ChildItem $dir -ErrorAction SilentlyContinue | Remove-Item -Force -Recurse -ErrorAction SilentlyContinue

$runLog = Join-Path $dir 'run.log'
function Log([string]$m) {
    $line = "$(Get-Date -Format 'HH:mm:ss.fff') $m"
    $line | Out-File $runLog -Append -Encoding utf8
}

Log "repro_etw start"
$dev = Get-PnpDevice | Where-Object { $_.InstanceId -match 'PCI\\VEN_17CB&DEV_1101' } | Select-Object -First 1
if (-not $dev) {
    Log "FATAL: QCA6390 PnP device not found"
    'ERROR: no QCA6390' | Set-Content (Join-Path $dir 'DONE.txt') -Encoding ascii
    exit 1
}
$id = $dev.InstanceId
Log "Device: $id"

# Locate Net class key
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
Log "NetKey: $netKey"

# Save original values
$savedDbg = @{}
foreach ($k in @($netKey, $svcParams)) {
    if ($k -and (Test-Path $k)) {
        $p = Get-ItemProperty $k -ErrorAction SilentlyContinue
        $hasLvl = ($null -ne $p.PSObject.Properties['MPGlobalDebugLevel'])
        $lvlVal = if ($hasLvl) { $p.MPGlobalDebugLevel } else { $null }
        $hasCmp = ($null -ne $p.PSObject.Properties['MPGlobalDebugComponents'])
        $cmpVal = if ($hasCmp) { $p.MPGlobalDebugComponents } else { $null }
        $savedDbg[$k] = @{ hasLvl = $hasLvl; lvl = $lvlVal; hasCmp = $hasCmp; cmp = $cmpVal }
    }
}
$origPcieMode = (Get-ItemProperty $pcieSvc -Name Mode -ErrorAction SilentlyContinue).Mode
Log "Saved origPcieMode=$origPcieMode"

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
$summaryRows.Add("Cycle | Type | Status | Problem | ElapsedSec | EtlBytes")

try {
    foreach ($k in $savedDbg.Keys) {
        Set-ItemProperty -Path $k -Name MPGlobalDebugLevel -Value 6 -Type DWord
        # Avoid signed overflow by keeping existing 0xFFFFFFFF if already set
        if (-not $savedDbg[$k].hasCmp) {
            Set-ItemProperty -Path $k -Name MPGlobalDebugComponents -Value ([int]-1) -Type DWord
        }
    }
    Log "Set MPGlobalDebugLevel=6"

    for ($i = 1; $i -le 8; $i++) {
        $type = if ($i -le 4) { 'toggle' } else { 'mode1000' }
        $etlPath = Join-Path $dir "c$i.etl"
        Log "=== Cycle $i ($type) ==="

        & logman.exe stop qcwdiag -ets 2>$null | Out-Null
        $lmOut = & logman.exe start qcwdiag -p "{bb6f5b93-635c-47be-816f-e895e77064a8}" 0xffffffff 0xff -o $etlPath -bs 1024 -nb 16 64 -ets 2>&1 | Out-String
        Log "logman start: $($lmOut.Trim())"

        Disable-PnpDevice -InstanceId $id -Confirm:$false -ErrorAction SilentlyContinue | Out-Null
        Start-Sleep -Seconds 2

        if ($type -eq 'mode1000') {
            Run-PcieMode 0x1000 (Join-Path $dir "c${i}_mode1000.log") 3
            Start-Sleep -Seconds 1
        }

        Enable-PnpDevice -InstanceId $id -Confirm:$false -ErrorAction SilentlyContinue | Out-Null
        $res = Wait-Dev $id 25
        Log "Cycle $i wait: Status=$($res.Status) Problem=$($res.Problem) Elapsed=$($res.Sec)s"

        $lmStop = & logman.exe stop qcwdiag -ets 2>&1 | Out-String
        Log "logman stop: $($lmStop.Trim())"

        Run-PcieMode 0x400 (Join-Path $dir "c${i}_mode400.log") 1
        Run-PcieMode 0x20  (Join-Path $dir "c${i}_mode20.log") 1

        $etlSize = if (Test-Path $etlPath) { (Get-Item $etlPath).Length } else { 0 }
        $summaryRows.Add("$i | $type | $($res.Status) | $($res.Problem) | $($res.Sec) | $etlSize")
    }
}
catch {
    Log "EXCEPTION: $($_.Exception.Message)"
}
finally {
    Log "Entering finally cleanup/recovery"
    & logman.exe stop qcwdiag -ets 2>$null | Out-Null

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
    # Wait briefly for IPv4 assignment and make sure ssh-listen.ps1 is run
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

# Decode ETL traces using C:\qcw\etwgrep.ps1
$grepPat = 'MHIInit|MHISetWlaon|BHIAlloc|MHIDownloadSBL|ERROR_|SeqNum|pci_configure_L1ss|pci_L1ss|ASPM|PARF_LTSSM|FWFileName|MemoryPatch|DmaAddress|BHI_STATUS|EXEC_ENV|fw_version|Calibration|Fail|fail|System Error|Target Failure'
$parsed = New-Object System.Collections.Generic.List[string]
$parsed.Add("Cycle | Type | Status | Seg0_Unaligned | Seg0_Aligned | SeqNum | BHI_ms | ERRCODE | DBG1 | DBG2 | DBG3 | WLAON_Before->After | RC_lnksta_dbg1 | EP_cap70 | SMMU_gfsr")

for ($i = 1; $i -le 8; $i++) {
    $type = if ($i -le 4) { 'toggle' } else { 'mode1000' }
    $etl = Join-Path $dir "c$i.etl"
    $filtOut = Join-Path $dir "c${i}_filtered.txt"
    $m400 = Join-Path $dir "c${i}_mode400.log"
    $m20  = Join-Path $dir "c${i}_mode20.log"

    $segU = '-'; $segA = '-'; $seq = '-'; $bhiMs = '-'; $err = '-'; $dbg1 = '-'; $dbg2 = '-'; $dbg3 = '-'; $wlB = '-'; $wlA = '-'
    if ((Test-Path $etl) -and ((Get-Item $etl).Length -gt 0)) {
        & powershell.exe -NoProfile -ExecutionPolicy Bypass -File 'C:\qcw\etwgrep.ps1' $etl $grepPat 150 | Set-Content -Path $filtOut -Encoding utf8
        $txtPath = "$etl.txt"
        if (Test-Path $txtPath) {
            $txtLines = Get-Content $txtPath
            $tStart = $null; $tExit = $null
            foreach ($ln in $txtLines) {
                if ($ln -match 'BHIAllocBHIeXferFwTable: Seg-0 unaligned Img:\s*(\S+)\s+aligned:(\S+)') { $segU = $Matches[1]; $segA = $Matches[2] }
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
                if ($ln -match 'MHISetWlaonPwrCtrl: Read register offset 0x1f8031c, val = (\S+)') { $wlB = $Matches[1] }
                if ($ln -match 'MHISetWlaonPwrCtrl: Read register new val = (\S+)') { $wlA = $Matches[1] }
            }
            if ($tStart -and $tExit) {
                $bhiMs = [math]::Round(($tExit - $tStart).TotalMilliseconds, 0)
            }
        }
    }

    $rcInfo = '-'; $epInfo = '-'; $gfsr = '-'
    if (Test-Path $m400) {
        $c4 = Get-Content $m400
        foreach ($ln in $c4) {
            if ($ln -match 'before dbi:.*?(lnksta \S+ dbg1 \S+)') { $rcInfo = $Matches[1] }
            if ($ln -match 'cap 70 id 10:\s*(.+)$') { $epInfo = $Matches[1].Trim() }
        }
    }
    if (Test-Path $m20) {
        $c2 = Get-Content $m20
        foreach ($ln in $c2) {
            if ($ln -match 'gfsr (\S+)') { $gfsr = $Matches[1] }
        }
    }

    $rowSum = $summaryRows[$i] -split ' \| '
    $stCol = if ($rowSum.Count -ge 3) { $rowSum[2] } else { '?' }
    $parsed.Add("$i | $type | $stCol | $segU | $segA | $seq | $bhiMs | $err | $dbg1 | $dbg2 | $dbg3 | ${wlB}->${wlA} | $rcInfo | $epInfo | $gfsr")
}

$parsed | Set-Content -Path (Join-Path $dir 'parsed_table.txt') -Encoding utf8
Log "repro_etw finished cleanly"
"DONE $(Get-Date -Format 'o')" | Set-Content -Path (Join-Path $dir 'DONE.txt') -Encoding ascii
