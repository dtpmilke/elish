Disable-PnpDevice -InstanceId 'ACPI\QCOM2518\12' -Confirm:$false -ErrorAction Continue
Get-PnpDevice -InstanceId 'ACPI\QCOM2518\12' | Select-Object Status,FriendlyName | Out-String
