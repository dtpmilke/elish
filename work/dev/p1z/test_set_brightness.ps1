$ErrorActionPreference = 'Continue'
$wmi = Get-WmiObject -Namespace root\wmi -Class WmiMonitorBrightness
Write-Output "Before: CurrentBrightness = $($wmi.CurrentBrightness)"

$m = Get-WmiObject -Namespace root\wmi -Class WmiMonitorBrightnessMethods
$res = $m.WmiSetBrightness(1, 80)
Write-Output "WmiSetBrightness result: $($res.ReturnValue)"

Start-Sleep -Seconds 1
$wmiAfter = Get-WmiObject -Namespace root\wmi -Class WmiMonitorBrightness
Write-Output "After: CurrentBrightness = $($wmiAfter.CurrentBrightness)"

# Restore to 75
$m.WmiSetBrightness(1, 75) | Out-Null
Write-Output "Restored to 75"
