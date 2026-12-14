# install-watchdog.ps1 — поставить сторожа и «безопасные» настройки питания/TDR для первой попытки GPU.
$ErrorActionPreference = 'Stop'
New-Item -ItemType Directory -Force C:\elish\gpu | Out-Null
Copy-Item $PSScriptRoot\gpu-watchdog.ps1, $PSScriptRoot\gpu-arm.ps1, $PSScriptRoot\gpu-collect.ps1 C:\elish\gpu\ -Force
$a = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument '-NoProfile -ExecutionPolicy Bypass -File C:\elish\gpu\gpu-watchdog.ps1'
$t = New-ScheduledTaskTrigger -AtStartup
Register-ScheduledTask -TaskName 'elish-gpu-wd' -Action $a -Trigger $t -User 'SYSTEM' -RunLevel Highest -Force | Out-Null
# экран не гасить (F1 компонента 0 = выкл MDSS/MMCX через PEP), не спать
powercfg /change monitor-timeout-ac 0; powercfg /change monitor-timeout-dc 0
powercfg /change standby-timeout-ac 0; powercfg /change standby-timeout-dc 0
# TDR: дольше ждать (первая загрузка GMU/SQE медленная), не уходить в 0x116 через 2 с
$g = 'HKLM:\SYSTEM\CurrentControlSet\Control\GraphicsDrivers'
Set-ItemProperty $g TdrDelay 20 -Type DWord; Set-ItemProperty $g TdrDdiDelay 30 -Type DWord
Set-ItemProperty $g TdrLimitCount 1 -Type DWord      # после первого TDR — не перезапускать в цикле
'ok: задача elish-gpu-wd, powercfg, TDR'
