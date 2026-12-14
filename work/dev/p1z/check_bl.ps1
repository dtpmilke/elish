$svc = Get-Service -Name "elishbl" -ErrorAction SilentlyContinue
if ($svc) {
    Write-Output "elishbl Service State: $($svc.Status)"
} else {
    Write-Output "elishbl service not found in Get-Service"
}

$drv = Get-CimInstance Win32_SystemDriver -Filter "Name='elishbl'" -ErrorAction SilentlyContinue
if ($drv) {
    Write-Output "elishbl Driver State: $($drv.State), Status: $($drv.Status)"
} else {
    Write-Output "elishbl driver not found in Win32_SystemDriver"
}

$pnp = Get-PnpDevice | Where-Object { $_.InstanceId -match 'ELISHBL|KTZ|Backlight' }
$pnp | Select-Object FriendlyName, InstanceId, Status, Problem | Format-Table -AutoSize
