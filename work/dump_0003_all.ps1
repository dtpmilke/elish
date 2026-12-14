$props = Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}\0003'
$props.PSObject.Properties | Select-Object Name, Value | Format-Table -AutoSize | Out-String | Write-Host
