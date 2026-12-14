$ErrorActionPreference = 'Continue'
Write-Host "=== 1. Disable elishusb (Start=4) so it stops polling DWC3 MMIO during xHCI/D3 transitions ==="
Set-ItemProperty -Path "HKLM:\SYSTEM\CurrentControlSet\Services\elishusb" -Name Start -Value 4 -Type DWord
$st = (Get-ItemProperty "HKLM:\SYSTEM\CurrentControlSet\Services\elishusb" -Name Start).Start
Write-Host "elishusb Start = $st (4 = Disabled)"

Write-Host "=== 2. Confirm RoleSwitchMode = 3 (safe boot) ==="
$rsm = (Get-ItemProperty "HKLM:\SYSTEM\CurrentControlSet\Enum\ACPI\QCOM0597\0\Device Parameters" -Name RoleSwitchMode).RoleSwitchMode
Write-Host "QCOM0597 RoleSwitchMode = $rsm"

Write-Host "=== 3. Flush C: volume cache ==="
Write-VolumeCache -DriveLetter C
Write-Host "READY_FOR_REBOOT"
