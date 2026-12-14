# e1g-keys.ps1 — только чтение: ключи устройства GPU0 (Enum, Device Parameters, класс), скрипты gpu-arm и сторожа.
$i = 'ACPI\VEN_QCOM&DEV_253A&SUBSYS_MTP08250&REV_011E\0'
$drv = (Get-PnpDeviceProperty -InstanceId $i DEVPKEY_Device_Driver).Data
"Driver key = $drv"
cmd /c "reg query `"HKLM\SYSTEM\CurrentControlSet\Enum\$i`" /s 2>&1"
"=== class key (без бинарных длинных)"
cmd /c "reg query `"HKLM\SYSTEM\CurrentControlSet\Control\Class\$drv`" 2>&1" | ? { $_.Length -lt 200 }
cmd /c "reg query `"HKLM\SYSTEM\CurrentControlSet\Control\GraphicsDrivers\Configuration`" 2>&1" | Select-Object -First 20
"=== gpu-arm.ps1 on tablet"
Get-Content C:\elish\gpu\gpu-arm.ps1
"=== watchdog task"
$t = Get-ScheduledTask elish-gpu-wd -EA SilentlyContinue
$t.Actions | fl Execute, Arguments
