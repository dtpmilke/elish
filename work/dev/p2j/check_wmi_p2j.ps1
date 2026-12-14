try {
    $b = Get-CimInstance -Namespace root/wmi -ClassName WmiMonitorBrightness
    Write-Host "WmiMonitorBrightness: $($b.CurrentBrightness)"
} catch {
    Write-Host "Cim WmiMonitorBrightness error: $_"
}

try {
    $m = Get-CimInstance -Namespace root/wmi -ClassName WmiMonitorBrightnessMethods
    Write-Host "WmiMonitorBrightnessMethods: $($m.InstanceName)"
} catch {
    Write-Host "Cim Methods error: $_"
}

# Check elishbl service and log
if (Test-Path "C:\elish\elishbl.log") {
    Write-Host "--- Tail elishbl.log ---"
    Get-Content "C:\elish\elishbl.log" -Tail 10
}
