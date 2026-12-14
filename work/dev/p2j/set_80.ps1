$m = Get-CimInstance -Namespace root/wmi -ClassName WmiMonitorBrightnessMethods
Write-Host "Setting brightness to 80%..."
Invoke-CimMethod -InputObject $m -MethodName WmiSetBrightness -Arguments @{ Timeout = 1; Brightness = 80 }
Start-Sleep -Seconds 1
$b = Get-CimInstance -Namespace root/wmi -ClassName WmiMonitorBrightness
Write-Host "Current brightness is now: $($b.CurrentBrightness)"
