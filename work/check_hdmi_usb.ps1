Get-PnpDevice -PresentOnly | Where-Object {
    $_.InstanceId -like 'USB\*' -or $_.Class -in @('Display','Monitor','USB','USBDevice')
} | Format-Table Status, Problem, Class, FriendlyName, InstanceId -AutoSize
