$ErrorActionPreference = 'Continue'
Write-Host "=== Querying WMI Brightness ==="
$b = Get-CimInstance -Namespace root\wmi -ClassName WmiMonitorBrightness -EA SilentlyContinue | Select-Object -First 1
Write-Host "Current WMI Brightness: $($b.CurrentBrightness)%"

$m = Get-CimInstance -Namespace root\wmi -ClassName WmiMonitorBrightnessMethods -EA SilentlyContinue | Select-Object -First 1
if (-not $m) {
    Write-Warning "WmiMonitorBrightnessMethods not found!"
    exit 1
}

$cur = $b.CurrentBrightness
$target1 = if ($cur -eq 70) { 80 } else { 70 }
Write-Host "Setting brightness to $target1%..."
Invoke-CimMethod -InputObject $m -MethodName WmiSetBrightness -Arguments @{Timeout=[uint32]1; Brightness=[byte]$target1} | Out-Null
Start-Sleep -Seconds 1

$bAfter = Get-CimInstance -Namespace root\wmi -ClassName WmiMonitorBrightness -EA SilentlyContinue | Select-Object -First 1
Write-Host "WMI Brightness after set: $($bAfter.CurrentBrightness)%"

Write-Host "Setting brightness back to $cur%..."
Invoke-CimMethod -InputObject $m -MethodName WmiSetBrightness -Arguments @{Timeout=[uint32]1; Brightness=[byte]$cur} | Out-Null
Start-Sleep -Seconds 1

$bFinal = Get-CimInstance -Namespace root\wmi -ClassName WmiMonitorBrightness -EA SilentlyContinue | Select-Object -First 1
Write-Host "WMI Brightness final: $($bFinal.CurrentBrightness)%"

Write-Host "=== elishbl.log tail ==="
Get-Content C:\Windows\elishbl.log -Tail 15
