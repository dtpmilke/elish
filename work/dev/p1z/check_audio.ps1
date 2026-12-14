$dev = Get-PnpDevice -InstanceId "ACPI\ELSH3541\0" -ErrorAction SilentlyContinue
Write-Output "Audio Device: $($dev.FriendlyName)"
Write-Output "Status: $($dev.Status)"
Write-Output "Problem: $($dev.Problem)"

$svc = Get-Service -Name "elishwav" -ErrorAction SilentlyContinue
if ($svc) {
    Write-Output "elishwav Service State: $($svc.Status)"
} else {
    Write-Output "elishwav service not found in Get-Service"
}

$drv = Get-CimInstance Win32_SystemDriver -Filter "Name='elishwav'" -ErrorAction SilentlyContinue
if ($drv) {
    Write-Output "elishwav Driver State: $($drv.State), Status: $($drv.Status)"
} else {
    Write-Output "elishwav driver not found in Win32_SystemDriver"
}
