# check_bt_devices.ps1
$bt = Get-PnpDevice -Class Bluetooth | Select-Object FriendlyName, InstanceId, Status, Problem
$bt | Format-Table -AutoSize | Out-String | Write-Host
