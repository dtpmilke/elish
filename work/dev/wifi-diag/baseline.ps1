$ErrorActionPreference = 'Continue'
$outDir = 'C:\elish\pkg\wifi_diag_out'
New-Item -ItemType Directory -Force -Path $outDir | Out-Null
$outFile = Join-Path $outDir 'baseline.txt'
$doneFile = Join-Path $outDir 'baseline.done'
if (Test-Path $doneFile) { Remove-Item $doneFile -Force }

$lines = New-Object System.Collections.Generic.List[string]
function Add-Sec([string]$title) {
    $lines.Add("")
    $lines.Add("==================== $title ====================")
}

Add-Sec "CONTEXT"
$lines.Add("Time: $(Get-Date -Format 'o')")
$lines.Add("User: $(whoami)")

Add-Sec "ELISH-WIFI.LOG STATS & TAIL"
$wifiLog = Join-Path $env:SystemRoot 'elish-wifi.log'
if (Test-Path $wifiLog) {
    $all = Get-Content $wifiLog
    $okCnt = ($all | Where-Object { $_ -match 'start: OK' }).Count
    $failCnt = ($all | Where-Object { $_ -match 'start: FAILED' }).Count
    $tryMatches = $all | Where-Object { $_ -match 'try \d+:' }
    $tryOk = ($tryMatches | Where-Object { $_ -match '\bOK\b' }).Count
    $lines.Add("Total lines: $($all.Count)")
    $lines.Add("start: OK = $okCnt, start: FAILED = $failCnt, try lines = $($tryMatches.Count), try OK = $tryOk")
    $lines.Add("--- Last 100 lines ---")
    $all | Select-Object -Last 100 | ForEach-Object { $lines.Add($_) }
} else {
    $lines.Add("MISSING: $wifiLog")
}

Add-Sec "PNP DEVICES"
Get-PnpDevice | Where-Object { $_.InstanceId -match 'VEN_17CB&DEV_1101|SMMU|ELISHPCIE' -or $_.FriendlyName -match 'QCA6390|Qualcomm.*Wi-Fi|elishpcie|SMMU' } |
    Format-Table Status, Problem, Class, FriendlyName, InstanceId -AutoSize | Out-String -Width 240 | ForEach-Object { $lines.Add($_) }

Add-Sec "DRIVERS SHA256"
$drvFiles = @(
    "$env:SystemRoot\System32\drivers\qcwlan6800sc81.sys",
    "$env:SystemRoot\System32\drivers\elishpcie.sys",
    "$env:SystemRoot\System32\drivers\qcsmmu8250.sys",
    "$env:SystemRoot\System32\drivers\qcpep8250.sys"
)
foreach ($f in $drvFiles) {
    if (Test-Path $f) {
        $it = Get-Item $f
        $h = (Get-FileHash -Algorithm SHA256 $f).Hash
        $lines.Add("$($it.FullName) | Size=$($it.Length) | Time=$($it.LastWriteTime.ToString('o')) | SHA256=$h")
    } else {
        $lines.Add("MISSING: $f")
    }
}

Add-Sec "QCWLAN NET CLASS REGISTRY"
$netClass = 'HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e972-e325-11ce-bfc1-08002be10318}'
$subkeys = Get-ChildItem $netClass -ErrorAction SilentlyContinue | Where-Object { $_.PSChildName -match '^\d{4}$' }
foreach ($sk in $subkeys) {
    $props = Get-ItemProperty $sk.PSPath -ErrorAction SilentlyContinue
    if ($props.MatchingDeviceId -match 'VEN_17CB&DEV_1101' -or $props.ComponentId -match 'VEN_17CB&DEV_1101' -or $props.DriverDesc -match '6390|Qualcomm') {
        $lines.Add("Key: $($sk.PSPath)")
        $props.PSObject.Properties | Where-Object {
            $_.Name -notmatch '^PS' -and -not ($_.Value -is [byte[]])
        } | Sort-Object Name | ForEach-Object {
            $val = $_.Value
            if ($val -is [int] -or $val -is [long] -or $val -is [uint32]) {
                $lines.Add("  $($_.Name) = $val (0x$('{0:X}' -f $val))")
            } else {
                $lines.Add("  $($_.Name) = $val")
            }
        }
    }
}

Add-Sec "SERVICES QCWLAN & ELISHPCIE"
foreach ($svcPath in @(
    'HKLM:\SYSTEM\CurrentControlSet\Services\qcwlan',
    'HKLM:\SYSTEM\CurrentControlSet\Services\qcwlan\Parameters',
    'HKLM:\SYSTEM\CurrentControlSet\Services\elishpcie'
)) {
    if (Test-Path $svcPath) {
        $lines.Add("Key: $svcPath")
        $p = Get-ItemProperty $svcPath
        $p.PSObject.Properties | Where-Object { $_.Name -notmatch '^PS' -and -not ($_.Value -is [byte[]]) } | Sort-Object Name | ForEach-Object {
            $val = $_.Value
            if ($val -is [int] -or $val -is [long] -or $val -is [uint32]) {
                $lines.Add("  $($_.Name) = $val (0x$('{0:X}' -f $val))")
            } else {
                $lines.Add("  $($_.Name) = $val")
            }
        }
    }
}

Add-Sec "C:\QCW LISTING & SCRIPTS"
if (Test-Path 'C:\qcw') {
    Get-ChildItem 'C:\qcw' | Format-Table Name, Length, LastWriteTime -AutoSize | Out-String -Width 200 | ForEach-Object { $lines.Add($_) }
    $scripts = Get-ChildItem 'C:\qcw' -Include *.ps1,*.cmd,*.bat -File -ErrorAction SilentlyContinue
    foreach ($sc in $scripts) {
        $lines.Add("--- $($sc.FullName) ---")
        Get-Content $sc.FullName | Select-Object -First 200 | ForEach-Object { $lines.Add($_) }
    }
} else {
    $lines.Add("MISSING: C:\qcw")
}

Add-Sec "LOGMAN PROVIDERS CHECK"
$prov = & logman.exe query providers 2>&1 | Out-String
($prov -split "`r?`n" | Where-Object { $_ -match 'qcw|wlan|bb6f5b93|qualcomm|ath' } | Select-Object -First 30) | ForEach-Object { $lines.Add($_) }

Add-Sec "ELISHPCIE MODE 0x20 & 0x400 DUMP"
$pcieSvc = 'HKLM:\SYSTEM\CurrentControlSet\Services\elishpcie'
$pcieLog = Join-Path $env:SystemRoot 'elishpcie.log'
$origMode = (Get-ItemProperty $pcieSvc -Name Mode -ErrorAction SilentlyContinue).Mode
$lines.Add("Original elishpcie Mode: $origMode")

try {
    & sc.exe stop elishpcie | Out-Null
    Start-Sleep 1

    foreach ($m in @(0x20, 0x400)) {
        $startCount = if (Test-Path $pcieLog) { (Get-Content $pcieLog).Count } else { 0 }
        Set-ItemProperty -Path $pcieSvc -Name Mode -Value $m -Type DWord
        $lines.Add("--- Running elishpcie Mode 0x$('{0:X}' -f $m) ---")
        $stOut = & sc.exe start elishpcie 2>&1 | Out-String
        $lines.Add("sc start: $($stOut.Trim())")
        Start-Sleep 1
        & sc.exe stop elishpcie | Out-Null
        Start-Sleep 1
        if (Test-Path $pcieLog) {
            $newLines = Get-Content $pcieLog | Select-Object -Skip $startCount
            $newLines | ForEach-Object { $lines.Add("  $_") }
        }
    }
} finally {
    if ($null -ne $origMode) {
        Set-ItemProperty -Path $pcieSvc -Name Mode -Value ([int]$origMode) -Type DWord
        $lines.Add("Restored elishpcie Mode = $origMode")
    }
}

$lines | Set-Content -Path $outFile -Encoding UTF8
'DONE' | Set-Content -Path $doneFile -Encoding ascii
