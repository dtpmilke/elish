# gpu-arm-od3.ps1 [-Disarm] — OD3: копия gpu-arm.ps1 (снят с планшета 17.11 11:08, work/runs/od3-gpu-arm-current.ps1),
# единственное отличие: вместо restart-device — старт из disabled-устройства (disable при необходимости + enable).
# Основание: OD2 — 1-й старт (enable из disabled) w0=0, 2-й (после restart) w0=c0000001, GMU 497/c88/e91.
# Гард: работающий qcdx (Status OK, Problem 0) НЕ останавливать. Остальное идентично оригиналу.
param([switch]$Disarm)
$svc = 'HKLM:\SYSTEM\CurrentControlSet\Services\QCDX'
$dev = (Get-PnpDevice -EA SilentlyContinue | ? { $_.InstanceId -like '*DEV_253A*' -and $_.Status -ne 'Unknown' } | Select-Object -First 1)   # 2026-11-12: после SOID-фикса два узла (011E=фантом Unknown, 0D1E=живой)
New-Item -ItemType Directory -Force C:\elish\gpu | Out-Null
if ($Disarm) { Set-ItemProperty $svc Start 4; Remove-Item C:\elish\gpu\armed -EA SilentlyContinue; 'QCDX Start=4'; return }
if (-not $dev) { throw 'нет устройства ACPI\QCOM253A (GPU0 спрятан? образ v8g-gpuoff?)' }
"$(Get-Date -f s) arm-od3 $($dev.InstanceId) status=$($dev.Status)" | Add-Content C:\elish\gpu\log.txt
Set-Content C:\elish\gpu\armed (Get-Date -f s)
Start-ScheduledTask elish-gpu-wd -EA SilentlyContinue   # сторож мог уже выйти (не взведён 10 мин)
Set-ItemProperty $svc Start 3
$cur = Get-PnpDevice -InstanceId $dev.InstanceId
if ($cur.Status -eq 'OK' -and $cur.Problem -eq 0) { throw 'GPU0 уже работает — OD3 не останавливает работающий qcdx' }
if ($cur.Status -ne 'Disabled') {
  "od3: disable $($dev.InstanceId) (status=$($cur.Status) problem=$($cur.Problem))" | Add-Content C:\elish\gpu\log.txt
  pnputil /disable-device "$($dev.InstanceId)" | Out-Null
  Start-Sleep 3
}
pnputil /enable-device "$($dev.InstanceId)" | Out-Null
Set-ItemProperty $svc Start 4          # сразу назад: следующая загрузка без qcdx
Start-Sleep 15
Get-PnpDevice -InstanceId $dev.InstanceId | Format-List Status, Problem, FriendlyName
Get-PnpDeviceProperty -InstanceId $dev.InstanceId DEVPKEY_Device_ProblemStatus, DEVPKEY_Device_ProblemCode -EA SilentlyContinue | ft KeyName, Data
