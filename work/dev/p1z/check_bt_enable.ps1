$ErrorActionPreference = 'Continue'
Write-Output "Enabling UART ACPI\QCOM2518\12..."
Enable-PnpDevice -InstanceId "ACPI\QCOM2518\12" -Confirm:$false
Start-Sleep -Seconds 3

$u = Get-PnpDevice -InstanceId "ACPI\QCOM2518\12"
Write-Output "UART Status: $($u.Status), Problem: $($u.Problem)"

Write-Output "Checking Bluetooth devices after UART enable:"
$bt = Get-PnpDevice | Where-Object { $_.InstanceId -match 'QCOM2571|UART_H4|BTH' }
$bt | Select-Object FriendlyName, InstanceId, Status, Problem | Format-Table -AutoSize
