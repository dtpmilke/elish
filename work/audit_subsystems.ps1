$ErrorActionPreference = 'Continue'

Write-Host "=== ELISH DEVICES ==="
Get-PnpDevice | Where-Object { $_.InstanceId -like "*ELISH*" } | Select-Object Status, Problem, FriendlyName, InstanceId | Format-Table -AutoSize

Write-Host "=== BATTERY & THERMAL DEVICES ==="
Get-PnpDevice | Where-Object { $_.Class -match 'Battery|Thermal|Sensor' } | Select-Object Status, Problem, FriendlyName, InstanceId | Format-Table -AutoSize

Write-Host "=== QCPEP PARAMETERS ==="
if (Test-Path 'HKLM:\SYSTEM\CurrentControlSet\Services\qcpep8250\Parameters') {
    Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Services\qcpep8250\Parameters' | Format-List
} else {
    Write-Host "No Parameters subkey in qcpep8250"
}

Write-Host "=== ELISHTSENS / ELISHEPSS REGISTRY ==="
Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Services\elishtsens' -ErrorAction SilentlyContinue | Format-List
Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Services\elishepss' -ErrorAction SilentlyContinue | Format-List
