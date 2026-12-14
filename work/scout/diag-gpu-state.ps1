# diag-gpu-state.ps1 — диагностика GPU (qcdx) на elish: сервис, файл драйвера, kd/BCD
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$OutputEncoding = [System.Text.Encoding]::UTF8

Write-Output "=== device DEV_253A service ==="
Get-PnpDeviceProperty -InstanceId 'ACPI\VEN_QCOM&DEV_253A&SUBSYS_MTP08250&REV_011E\0' -KeyName 'DEVPKEY_Device_Service','DEVPKEY_Device_DriverVersion','DEVPKEY_Device_DriverDate' |
  Format-Table KeyName, Data -AutoSize

Write-Output "=== system drivers qcdx/adreno ==="
Get-CimInstance Win32_SystemDriver | Where-Object { $_.Name -match 'qcdx|adreno' } |
  Format-List Name, State, StartMode, PathName

Write-Output "=== service registry Start values ==="
Get-ChildItem HKLM:\SYSTEM\CurrentControlSet\Services |
  Where-Object { $_.PSChildName -match 'qcdx|adreno' } |
  ForEach-Object {
    $p = Get-ItemProperty $_.PSPath
    [PSCustomObject]@{ Service = $_.PSChildName; Start = $p.Start; ImagePath = $p.ImagePath }
  } | Format-List

Write-Output "=== qcdxkm8250.sys in System32\drivers ==="
$sys = 'C:\Windows\System32\drivers\qcdxkm8250.sys'
if (Test-Path $sys) {
  Get-Item $sys | Format-List Length, LastWriteTime
  Write-Output ("sha1: " + (Get-FileHash $sys -Algorithm SHA1).Hash)
} else {
  Write-Output "NOT FOUND: $sys"
  Get-ChildItem 'C:\Windows\System32\drivers' -Filter 'qc*.sys' | Select-Object Name, Length
}

Write-Output "=== bcdedit {current} debug ==="
bcdedit.exe /enum '{current}' | Select-String -Pattern 'debug|kd|testsign|nointegrity'
