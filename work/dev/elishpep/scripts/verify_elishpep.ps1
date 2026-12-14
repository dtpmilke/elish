<#
.SYNOPSIS
    Verifies elishpep.sys runtime status, Kernel-Processor-Power events, CPU frequencies,
    and companion drivers on the tablet over SSH.

.DESCRIPTION
    Checks on the target tablet:
      1. elishpep service state (expect Running), Parameters\Guard (expect 0), and
         Parameters\Status telemetry.
      2. Runs C:\elish\pkg\elishpep\elishpep-cli.exe if present.
      3. Queries System event log since last boot for Kernel-Processor-Power:
         - Event 54 (expect 0 after boot)
         - Event 55 (PerformanceImplementation, NominalFrequency, MaximumPerformancePercent for all 8 cores)
      4. Queries Win32_Processor (CurrentClockSpeed, MaxClockSpeed) and Processor Information
         performance counters (\Processor Information(*)\Processor Frequency and % Processor Performance,
         plus WMI Win32_PerfFormattedData_Counters_ProcessorInformation fallback for localized OS).
      5. Checks elishtsens (Running, ThermCtl=0), qcpep (EnableProcessorManagement=0),
         and qcdxkm8250 (OK / Running).

.EXAMPLE
    .\verify_elishpep.ps1
#>
[CmdletBinding()]
param(
    [string]$HostAddr     = 'user@192.0.2.1',
    [string]$CliPath      = 'C:\elish\pkg\elishpep\elishpep-cli.exe',
    [string]$IdentityFile = 'C:\elish-pc\secrets\elish_ed25519'
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$sshOpts = @('-o', 'BatchMode=yes', '-o', 'ConnectTimeout=10', '-o', 'StrictHostKeyChecking=accept-new', '-o', 'UserKnownHostsFile=NUL')
if (-not [string]::IsNullOrWhiteSpace($IdentityFile) -and (Test-Path -LiteralPath $IdentityFile -PathType Leaf)) {
    $sshOpts = @('-i', $IdentityFile) + $sshOpts
}

function Invoke-RemotePowerShell {
    param(
        [Parameter(Mandatory)][string]$Target,
        [Parameter(Mandatory)][string]$ScriptText
    )
    $ScriptText | & ssh @sshOpts $Target "powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -Command -"
    if ($LASTEXITCODE -ne 0) {
        throw "Remote PowerShell command failed on $Target (exit code $LASTEXITCODE)."
    }
}

$remoteVerifyTemplate = @'
$ErrorActionPreference = 'Continue'
$cliPath = '__CLI_PATH__'

$os = Get-CimInstance Win32_OperatingSystem
$bootTime = $os.LastBootUpTime
Write-Host ("=== System Boot Time: {0} ===" -f $bootTime.ToString('yyyy-MM-dd HH:mm:ss'))

# 1. elishpep service, Guard, and Parameters\Status
Write-Host "`n--- [1] elishpep Service & Telemetry ---"
$svc = Get-Service -Name 'elishpep' -ErrorAction SilentlyContinue
if ($null -eq $svc) {
    Write-Host "FAIL: elishpep service not found"
} else {
    Write-Host ("Service elishpep : Status={0}, StartType={1}" -f $svc.Status, $svc.StartType)
}

$paramsPath = 'HKLM:\SYSTEM\CurrentControlSet\Services\elishpep\Parameters'
$statusPath = "$paramsPath\Status"
if (Test-Path $paramsPath) {
    $p = Get-ItemProperty -Path $paramsPath
    $guardVal = if ($null -ne $p.PSObject.Properties['Guard']) { $p.Guard } else { '<unset>' }
    $regPep   = if ($null -ne $p.PSObject.Properties['RegisterAsPep']) { $p.RegisterAsPep } else { '<unset>' }
    Write-Host ("Parameters       : RegisterAsPep={0}, EnableGuard={1}, Guard={2} (expect 0)" -f $regPep, $p.EnableGuard, $guardVal)
} else {
    Write-Host "WARN: $paramsPath not found"
}

if (Test-Path $statusPath) {
    Write-Host "Parameters\Status:"
    $st = Get-ItemProperty -Path $statusPath
    $st.PSObject.Properties |
        Where-Object { $_.Name -notmatch '^PS(Path|ParentPath|ChildName|Drive|Provider)$' } |
        Select-Object Name, Value |
        Format-Table -AutoSize | Out-String | Write-Host
} else {
    Write-Host "WARN: $statusPath not found"
}

# 2. elishpep-cli.exe
Write-Host "--- [2] elishpep-cli.exe ---"
if (Test-Path -LiteralPath $cliPath -PathType Leaf) {
    & $cliPath
} else {
    Write-Host "Skip: $cliPath not present"
}

# 3. Kernel-Processor-Power Event 54 and Event 55 since last boot
Write-Host "`n--- [3] Kernel-Processor-Power Events (since boot) ---"
$ev54 = @(Get-WinEvent -FilterHashtable @{
    LogName      = 'System'
    ProviderName = 'Microsoft-Windows-Kernel-Processor-Power'
    Id           = 54
    StartTime    = $bootTime
} -ErrorAction SilentlyContinue)

Write-Host ("Event 54 count (expect 0): {0}" -f $ev54.Count)
if ($ev54.Count -gt 0) {
    $ev54 | Select-Object -First 8 TimeCreated, Message | Format-Table -Wrap -AutoSize | Out-String | Write-Host
}

$ev55 = @(Get-WinEvent -FilterHashtable @{
    LogName      = 'System'
    ProviderName = 'Microsoft-Windows-Kernel-Processor-Power'
    Id           = 55
    StartTime    = $bootTime
} -ErrorAction SilentlyContinue)

Write-Host ("Event 55 count (expect 8): {0}" -f $ev55.Count)
if ($ev55.Count -gt 0) {
    $rows = foreach ($e in $ev55) {
        $xml = [xml]$e.ToXml()
        $map = @{}
        foreach ($d in $xml.Event.EventData.Data) {
            if ($null -ne $d.Name) { $map[$d.Name] = $d.'#text' }
        }
        [PSCustomObject]@{
            Group          = $map['Group']
            Core           = [int]$map['Number']
            PerfImpl       = $map['PerformanceImplementation']
            NominalFreqMHz = $map['NominalFrequency']
            MaxPerfPct     = $map['MaximumPerformancePercent']
            MinPerfPct     = $map['MinimumPerformancePercent']
            NominalPerf    = $map['NominalPerformance']
            HighestPerf    = $map['HighestPerformance']
        }
    }
    $rows | Sort-Object Core | Format-Table -AutoSize | Out-String | Write-Host
}

# 4. Win32_Processor & Processor Information counters
Write-Host "--- [4] CPU Clock Speed & Performance Counters ---"
Get-CimInstance Win32_Processor |
    Select-Object DeviceID, Name, CurrentClockSpeed, MaxClockSpeed, NumberOfCores, NumberOfLogicalProcessors |
    Format-Table -AutoSize | Out-String | Write-Host

$counterOk = $false
try {
    $samples = (Get-Counter -Counter @(
        '\Processor Information(*)\Processor Frequency',
        '\Processor Information(*)\% Processor Performance'
    ) -ErrorAction Stop).CounterSamples
    $samples |
        Select-Object InstanceName, @{N='Counter';E={($_.Path -split '\\')[-1]}}, @{N='Value';E={[math]::Round($_.CookedValue, 1)}} |
        Sort-Object InstanceName, Counter |
        Format-Table -AutoSize | Out-String | Write-Host
    $counterOk = $true
} catch {
    Write-Host ("Note: English Get-Counter path unavailable ({0}); using WMI ProcessorInformation." -f $_.Exception.Message)
}

if (-not $counterOk) {
    Get-CimInstance Win32_PerfFormattedData_Counters_ProcessorInformation -ErrorAction SilentlyContinue |
        Select-Object Name, ProcessorFrequency, PercentProcessorPerformance |
        Sort-Object Name |
        Format-Table -AutoSize | Out-String | Write-Host
}

# 5. Companion drivers: elishtsens, qcpep, qcdxkm8250
Write-Host "--- [5] Companion Drivers & Safety Checks ---"
$tsensSvc = Get-Service -Name 'elishtsens' -ErrorAction SilentlyContinue
$tsensTherm = (Get-ItemProperty -Path 'HKLM:\SYSTEM\CurrentControlSet\Services\elishtsens' -Name 'ThermCtl' -ErrorAction SilentlyContinue).ThermCtl
Write-Host ("elishtsens : Status={0}, ThermCtl={1} (expect Running, ThermCtl=0)" -f $(if ($tsensSvc) { $tsensSvc.Status } else { '<missing>' }), $(if ($null -ne $tsensTherm) { $tsensTherm } else { '<unset>' }))

$qcpepEpm = (Get-ItemProperty -Path 'HKLM:\SYSTEM\CurrentControlSet\Services\qcpep\Parameters' -Name 'EnableProcessorManagement' -ErrorAction SilentlyContinue).EnableProcessorManagement
Write-Host ("qcpep      : EnableProcessorManagement={0} (expect 0)" -f $(if ($null -ne $qcpepEpm) { $qcpepEpm } else { '<unset>' }))

$gpuSvc = Get-Service -Name 'qcdxkm8250' -ErrorAction SilentlyContinue
$gpuPnp = @(Get-PnpDevice -PresentOnly -ErrorAction SilentlyContinue | Where-Object { $_.Service -eq 'qcdxkm8250' -or $_.FriendlyName -match 'Adreno' })
$gpuStatus = if ($gpuPnp.Count -gt 0) { ($gpuPnp | ForEach-Object { "$($_.Status)($($_.Problem)):$($_.FriendlyName)" }) -join '; ' } else { '<no PnP match>' }
Write-Host ("qcdxkm8250 : Service={0}, PnP={1} (expect OK)" -f $(if ($gpuSvc) { $gpuSvc.Status } else { '<missing>' }), $gpuStatus)
'@

$remoteScript = $remoteVerifyTemplate.Replace('__CLI_PATH__', $CliPath)
Invoke-RemotePowerShell -Target $HostAddr -ScriptText $remoteScript
