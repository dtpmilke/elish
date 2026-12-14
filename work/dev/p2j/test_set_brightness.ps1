$m = Get-CimInstance -Namespace root/wmi -ClassName WmiMonitorBrightnessMethods
Write-Host "Setting brightness to 40%..."
Invoke-CimMethod -InputObject $m -MethodName WmiSetBrightness -Arguments @{ Timeout = 1; Brightness = 40 }

Start-Sleep -Seconds 1
$b = Get-CimInstance -Namespace root/wmi -ClassName WmiMonitorBrightness
Write-Host "New brightness: $($b.CurrentBrightness)"

# Check elishbl
$syncLog = "C:\elish\brightness_sync.log"
if (Test-Path $syncLog) {
    Write-Host "--- brightness_sync.log ---"
    Get-Content $syncLog -Tail 5
}
