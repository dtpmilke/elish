<#
.SYNOPSIS
    Проверка энергопотребления в Modern Standby (S0ix / DRIPS) на Xiaomi Pad 5 Pro (elish).
    Запускать на планшете (желательно от имени Администратора).
#>
[CmdletBinding()]
param(
    [ValidateSet("report", "before", "after")]
    [string]$Phase = "report",
    [string]$OutDir = ""
)

$ErrorActionPreference = "Continue"
if ([string]::IsNullOrWhiteSpace($OutDir)) { $OutDir = Join-Path $PSScriptRoot "out" }
if (-not (Test-Path $OutDir)) { New-Item -ItemType Directory -Path $OutDir -Force | Out-Null }

$isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
if (-not $isAdmin) { Write-Warning "Запущено без прав Администратора: powercfg /sleepstudy может не выполниться." }

function Get-BatterySnapshot {
    $statuses = @(Get-CimInstance -Namespace "root\wmi" -ClassName "BatteryStatus" -ErrorAction SilentlyContinue)
    $fullCaps = @(Get-CimInstance -Namespace "root\wmi" -ClassName "BatteryFullChargedCapacity" -ErrorAction SilentlyContinue)
    $win32Bat = @(Get-CimInstance -ClassName "Win32_Battery" -ErrorAction SilentlyContinue)
    $remMwh = 0; $fullMwh = 0; $dischargeMw = 0; $chargeMw = 0; $powerOnline = $false
    foreach ($s in $statuses) {
        if ($null -ne $s.RemainingCapacity -and $s.RemainingCapacity -lt 0xFFFFFFFF) { $remMwh += [int64]$s.RemainingCapacity }
        if ($null -ne $s.DischargeRate -and $s.DischargeRate -lt 0xFFFFFFFF) { $dischargeMw += [int64]$s.DischargeRate }
        if ($null -ne $s.ChargeRate -and $s.ChargeRate -lt 0xFFFFFFFF) { $chargeMw += [int64]$s.ChargeRate }
        if ($s.PowerOnline) { $powerOnline = $true }
    }
    foreach ($f in $fullCaps) {
        if ($null -ne $f.FullChargedCapacity -and $f.FullChargedCapacity -lt 0xFFFFFFFF) { $fullMwh += [int64]$f.FullChargedCapacity }
    }
    $pct = if ($fullMwh -gt 0 -and $remMwh -gt 0) { [math]::Round(($remMwh / $fullMwh) * 100.0, 2) }
           elseif ($win32Bat.Count -gt 0) { ($win32Bat | Measure-Object -Property EstimatedChargeRemaining -Average).Average }
           else { $null }
    [PSCustomObject]@{
        TimestampUtc = (Get-Date).ToUniversalTime().ToString("o")
        TimestampLocal = (Get-Date).ToString("yyyy-MM-dd HH:mm:ss")
        RemainingMwh = $remMwh; FullChargedMwh = $fullMwh; Percent = $pct
        DischargeRateMw = $dischargeMw; ChargeRateMw = $chargeMw; PowerOnline = $powerOnline
    }
}

function Find-ElishSleepSt {
    foreach ($p in @((Join-Path $PSScriptRoot "elishsleepst.exe"), "C:\elish\elishsleepst.exe", "C:\elish\sleep\elishsleepst.exe", "C:\Windows\System32\elishsleepst.exe")) {
        if (Test-Path $p) { return $p }
    }
    $cmd = Get-Command "elishsleepst.exe" -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
    return $null
}

function Get-AossCounters {
    $exe = Find-ElishSleepSt
    if (-not $exe) { return [PSCustomObject]@{ Available = $false; Path = $null; RawText = $null } }
    $raw = (& $exe 2>&1 | Out-String).Trim()
    [PSCustomObject]@{ Available = $true; Path = $exe; RawText = $raw }
}

$bat = Get-BatterySnapshot
$aoss = Get-AossCounters
Write-Host "=== elish Sleep / DRIPS Check ($Phase) ===" -ForegroundColor Cyan
Write-Host ("Время: {0} | Батарея: {1}/{2} mWh ({3}%), AC={4}, Разряд={5} mW" -f $bat.TimestampLocal, $bat.RemainingMwh, $bat.FullChargedMwh, $bat.Percent, $bat.PowerOnline, $bat.DischargeRateMw)
if ($aoss.Available) { Write-Host "AOSS ($($aoss.Path)):`n$($aoss.RawText)" -ForegroundColor Green }
else { Write-Host "AOSS (elishsleepst.exe): не найден." -ForegroundColor Yellow }

$beforeFile = Join-Path $OutDir "snapshot_before.json"
if ($Phase -eq "before") {
    [PSCustomObject]@{ Battery = $bat; Aoss = $aoss } | ConvertTo-Json -Depth 5 | Set-Content -Path $beforeFile -Encoding UTF8
    Write-Host "[+] Baseline сохранён: $beforeFile. Отключите USB, усыпите планшет кнопкой на 5-15 мин, затем запустите: .\check_sleep.ps1 -Phase after"
    exit 0
}

if ($Phase -eq "after") {
    $afterFile = Join-Path $OutDir "snapshot_after.json"
    [PSCustomObject]@{ Battery = $bat; Aoss = $aoss } | ConvertTo-Json -Depth 5 | Set-Content -Path $afterFile -Encoding UTF8
    if (Test-Path $beforeFile) {
        $prev = Get-Content -Path $beforeFile -Raw -Encoding UTF8 | ConvertFrom-Json
        $sec = ([datetime]::Parse($bat.TimestampUtc) - [datetime]::Parse($prev.Battery.TimestampUtc)).TotalSeconds
        $dmwh = [int64]$prev.Battery.RemainingMwh - [int64]$bat.RemainingMwh
        Write-Host ("`nДельта сна: {0:N1} мин ({1:N0} с), потрачено {2} mWh ({3}% -> {4}%)" -f ($sec/60.0), $sec, $dmwh, $prev.Battery.Percent, $bat.Percent)
        if ($sec -gt 0) {
            $mw = $dmwh / ($sec / 3600.0)
            Write-Host ("Средний расход: {0:N1} мВт ({1:N3} Вт)" -f $mw, ($mw / 1000.0))
        }
    } else { Write-Warning "$beforeFile не найден." }
}

$kp = Get-WinEvent -FilterHashtable @{ LogName="System"; ProviderName="Microsoft-Windows-Kernel-Power"; Id=506,507 } -MaxEvents 10 -ErrorAction SilentlyContinue
if ($kp) {
    Write-Host "`n=== Kernel-Power 506/507 ===" -ForegroundColor Cyan
    $kp | Select-Object TimeCreated, Id, @{N="Summary";E={($_.Message -split "`r?`n")[0]}} | Format-Table -AutoSize | Out-String | Write-Host
}
if (Test-Path "C:\Windows\elishnt.log") {
    Write-Host "=== Хвост C:\Windows\elishnt.log ===" -ForegroundColor Cyan
    Get-Content "C:\Windows\elishnt.log" -Tail 15 -ErrorAction SilentlyContinue | Write-Host
}

$ts = Get-Date -Format "yyyyMMdd-HHmmss"
$ssPath = Join-Path $OutDir "sleepstudy-$Phase-$ts.html"
$brPath = Join-Path $OutDir "batteryreport-$Phase-$ts.html"
& powercfg /sleepstudy /output $ssPath
& powercfg /batteryreport /output $brPath
Write-Host "[+] Отчёты: $ssPath ; $brPath"
