$ErrorActionPreference = 'Continue'
Write-Output "Enabling Bluetooth Radio QCA_SHB\UART_H4_CHE\3&3953B287&0&4097..."
Enable-PnpDevice -InstanceId "QCA_SHB\UART_H4_CHE\3&3953B287&0&4097" -Confirm:$false
Start-Sleep -Seconds 4

Write-Output "Checking all Bluetooth devices:"
$bt = Get-PnpDevice | Where-Object { $_.InstanceId -match 'QCOM2571|UART_H4|BTH' -or $_.Class -eq 'Bluetooth' }
$bt | Select-Object FriendlyName, InstanceId, Status, Problem | Format-Table -AutoSize
