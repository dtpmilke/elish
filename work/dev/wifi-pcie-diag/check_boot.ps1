param([int]$SkipLines = 0)
$ErrorActionPreference = 'Continue'
$wLog = Join-Path $env:SystemRoot 'elish-wifi.log'
$lines = if (Test-Path $wLog) { @(Get-Content $wLog) } else { @() }
$total = $lines.Count
Write-Output "WIFI_LOG_TOTAL=$total"
if ($total -gt $SkipLines) {
    $lines | Select-Object -Skip $SkipLines | ForEach-Object { Write-Output "WLOG: $_" }
} elseif ($SkipLines -eq 0 -and $total -gt 0) {
    $lines | Select-Object -Last 6 | ForEach-Object { Write-Output "WLOG: $_" }
}
$dev = Get-PnpDevice | Where-Object { $_.InstanceId -match 'PCI\\VEN_17CB&DEV_1101' } | Select-Object -First 1
Write-Output "QCA=$($dev.Status)|$($dev.Problem)"
$bat = Get-CimInstance Win32_Battery -ErrorAction SilentlyContinue | Select-Object -First 1
Write-Output "BAT=$($bat.Status)|$($bat.EstimatedChargeRemaining)|$($bat.BatteryStatus)"
