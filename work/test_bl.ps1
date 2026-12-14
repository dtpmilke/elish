$ErrorActionPreference = 'Continue'
Write-Host "=== TESTING WMI BRIGHTNESS WITHOUT ELISHBL ==="

Stop-Service elishbl -Force
Start-Sleep -Seconds 1

$m = Get-WmiObject -Namespace root\wmi -Class WmiMonitorBrightnessMethods
$res = $m.WmiSetBrightness(1, 50)
Start-Sleep -Seconds 1
$cur = (Get-WmiObject -Namespace root\wmi -Class WmiMonitorBrightness).CurrentBrightness
Write-Host "WmiSetBrightness to 50 result: $($res.ReturnValue), WMI reports: $cur"

# Check elishbl log to see if any KTZ8866 write occurred
Write-Host "Checking if KTZ8866 received any write while elishbl was stopped:"
Get-Content C:\Windows\elishbl.log -Tail 3

# Now restart elishbl
Start-Service elishbl
$res2 = $m.WmiSetBrightness(1, 75)
Start-Sleep -Seconds 1
$cur2 = (Get-WmiObject -Namespace root\wmi -Class WmiMonitorBrightness).CurrentBrightness
Write-Host "With elishbl running, set to 75. WMI reports: $cur2"
Get-Content C:\Windows\elishbl.log -Tail 3
