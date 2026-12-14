$m = Get-WmiObject -Namespace root\wmi -Class WmiMonitorBrightnessMethods
Write-Host "Setting brightness to 0%..."
$m.WmiSetBrightness(1, 0) | Out-Null
Start-Sleep -Seconds 2
Write-Host "Restoring brightness to 75%..."
$m.WmiSetBrightness(1, 75) | Out-Null
Start-Sleep -Seconds 1
Write-Host "Restored!"
Get-Content C:\Windows\elishbl.log -Tail 4
