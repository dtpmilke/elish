Write-Host "=== PMIC / SPMI / GPIO / PEP / Batt / USB devices ==="
Get-PnpDevice | Where-Object {
    $_.FriendlyName -match 'PMIC|SPMI|GPIO|PEP|Battery|Type-C|USB|Synopsys|Power Engine|TCC|UCM|Charger' -or
    $_.InstanceId -match 'QCOM2582|QCOM257D|QCOM0597|QCOM2519|PM01|PMIC|SPMI'
} | Where-Object { $_.Status -ne 'Unknown' } | Format-Table Status, Problem, Service, FriendlyName, InstanceId -AutoSize

Write-Host "=== ALL Present devices with Error/Problem != 0 ==="
Get-PnpDevice -PresentOnly | Where-Object { $_.Status -ne 'OK' } | Format-Table Status, Problem, Service, FriendlyName, InstanceId -AutoSize

Write-Host "=== UCM / Type-C Device Interfaces in Registry ==="
reg query "HKLM\SYSTEM\CurrentControlSet\Control\DeviceClasses\{e6f1aa1c-7f3b-4473-b2e8-c97d8ac71d53}" /s 2>&1 | Select-Object -First 20
reg query "HKLM\SYSTEM\CurrentControlSet\Control\DeviceClasses\{86e0d1e0-8089-11d0-9ce4-08003e301f73}" 2>&1 | Select-Object -First 10
