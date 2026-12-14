$ErrorActionPreference = 'Continue'
$blParams = Get-ItemProperty -Path "HKLM:\SYSTEM\CurrentControlSet\Services\elishbl\Parameters" -ErrorAction SilentlyContinue
if ($blParams) {
    Write-Output "elishbl Parameters:"
    $blParams | Format-List
} else {
    Write-Output "elishbl Parameters key not found"
}

# Check WmiMonitorBrightness
$wmi = Get-WmiObject -Namespace root\wmi -Class WmiMonitorBrightness -ErrorAction SilentlyContinue
if ($wmi) {
    Write-Output "WmiMonitorBrightness CurrentBrightness: $($wmi.CurrentBrightness)"
} else {
    Write-Output "WmiMonitorBrightness not supported"
}
