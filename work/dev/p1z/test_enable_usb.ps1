$ErrorActionPreference = 'Continue'
Write-Output "Enabling USB Controller ACPI\QCOM0597\0..."
Enable-PnpDevice -InstanceId "ACPI\QCOM0597\0" -Confirm:$false
Start-Sleep -Seconds 3

Write-Output "USB devices after enable:"
$dev = Get-PnpDevice | Where-Object { $_.InstanceId -like "*QCOM0597*" -or $_.Class -eq 'USB' }
$dev | Select-Object Class, FriendlyName, InstanceId, Status, Problem | Format-Table -AutoSize
