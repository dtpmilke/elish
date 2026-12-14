$m = Get-CimInstance -Namespace root/wmi -ClassName WmiMonitorBrightnessMethods
Invoke-CimMethod -InputObject $m -MethodName WmiSetBrightness -Arguments @{ Timeout = 1; Brightness = 65 }
$b = Get-CimInstance -Namespace root/wmi -ClassName WmiMonitorBrightness
Write-Host "Live brightness is set to: $($b.CurrentBrightness)%"
