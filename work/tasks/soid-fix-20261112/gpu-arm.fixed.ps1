# gpu-arm.ps1 [-Disarm] — «одноразовый» запуск qcdx без перезагрузки.
# Идея: в покое служба QCDX Start=4 (отключена) => при любой загрузке (в т.ч. после зависания и старым образом,
# где у GPU0 адреса SM8150) qcdx НЕ грузится, работает BasicDisplay. Для попытки: Start=3, restart устройства GPU0
# (драйвер грузится сейчас), и СРАЗУ Start=4 обратно — загруженный драйвер это не выгружает, а следующая загрузка
# снова будет без qcdx. Флаг C:\elish\gpu\armed — для сторожа.
param([switch]$Disarm)
$svc = 'HKLM:\SYSTEM\CurrentControlSet\Services\QCDX'
$dev = (Get-PnpDevice -EA SilentlyContinue | ? { $_.InstanceId -like '*DEV_253A*' -and $_.Status -ne 'Unknown' } | Select-Object -First 1)   # 2026-11-12: после SOID-фикса два узла (011E=фантом Unknown, 0D1E=живой)
New-Item -ItemType Directory -Force C:\elish\gpu | Out-Null
if ($Disarm) { Set-ItemProperty $svc Start 4; Remove-Item C:\elish\gpu\armed -EA SilentlyContinue; 'QCDX Start=4'; return }
if (-not $dev) { throw 'нет устройства ACPI\QCOM253A (GPU0 спрятан? образ v8g-gpuoff?)' }
"$(Get-Date -f s) arm $($dev.InstanceId) status=$($dev.Status)" | Add-Content C:\elish\gpu\log.txt
Set-Content C:\elish\gpu\armed (Get-Date -f s)
Start-ScheduledTask elish-gpu-wd -EA SilentlyContinue   # сторож мог уже выйти (не взведён 10 мин)
Set-ItemProperty $svc Start 3
pnputil /enable-device "$($dev.InstanceId)" | Out-Null
pnputil /restart-device "$($dev.InstanceId)"
Set-ItemProperty $svc Start 4          # сразу назад: следующая загрузка без qcdx
Start-Sleep 15
Get-PnpDevice -InstanceId $dev.InstanceId | Format-List Status, Problem, FriendlyName
Get-PnpDeviceProperty -InstanceId $dev.InstanceId DEVPKEY_Device_ProblemStatus, DEVPKEY_Device_ProblemCode -EA SilentlyContinue | ft KeyName, Data
