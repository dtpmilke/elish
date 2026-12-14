$ErrorActionPreference = 'Continue'

Write-Host "=== 1. Stop GTA VC ==="
taskkill /F /IM gta-vc.exe 2>$null | Out-Null

Write-Host "=== 2. Enable DirectPlay (for classic DX8/DX9 games) ==="
dism /online /enable-feature /featurename:DirectPlay /all /norestart

Write-Host "=== 3. Verify USB OTG registry (QCOM0597 Force Host) ==="
$devKey = "HKLM:\SYSTEM\CurrentControlSet\Enum\ACPI\QCOM0597\0"
$prmKey = "$devKey\Device Parameters"
$cf = (Get-ItemProperty $devKey -Name ConfigFlags -EA SilentlyContinue).ConfigFlags
$rsm = (Get-ItemProperty $prmKey -Name RoleSwitchMode -EA SilentlyContinue).RoleSwitchMode
Write-Host "QCOM0597 ConfigFlags=$cf, RoleSwitchMode=$rsm"
if ($cf -ne 0) {
    Set-ItemProperty -Path $devKey -Name ConfigFlags -Value 0 -Type DWord
    Write-Host "Fixed ConfigFlags -> 0"
}
if ($rsm -ne 1) {
    Set-ItemProperty -Path $prmKey -Name RoleSwitchMode -Value 1 -Type DWord
    Write-Host "Fixed RoleSwitchMode -> 1 (Force Host)"
}

Write-Host "=== 4. Verify Type-C / PD services start type ==="
Get-Service qcpmictcc, qcusbctcpm, urssynopsys, UcmCx0101, UcmTcpciCx0101 -EA SilentlyContinue | Format-Table Name, Status, StartType -AutoSize

Write-Host "=== 5. Flush volume cache C: ==="
Write-VolumeCache -DriveLetter C
Start-Sleep -Seconds 2

Write-Host "=== 6. Rebooting tablet now (shutdown /r /t 2) ==="
shutdown /r /t 2
