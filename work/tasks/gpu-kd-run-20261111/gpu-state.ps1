$ErrorActionPreference = 'SilentlyContinue'
$id = 'ACPI\VEN_QCOM&DEV_253A&SUBSYS_MTP08250&REV_011E\0'
'=== QCDX service ==='
'Start=' + (Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Services\QCDX').Start
'=== GPU0 device ==='
$d = Get-PnpDevice -InstanceId $id
'Status=' + $d.Status + ' Problem=' + $d.Problem + ' Name=' + $d.FriendlyName
'=== Display class ==='
Get-PnpDevice -Class Display | ForEach-Object { $_.Status + ' | ' + $_.FriendlyName + ' | ' + $_.InstanceId }
'=== watchdog flags ==='
'armed=' + (Test-Path 'C:\elish\gpu\armed') + ' gpu-ok=' + (Test-Path 'C:\elish\gpu\gpu-ok')
'wd task=' + (Get-ScheduledTask -TaskName 'elish-gpu-wd').State
'=== qcdx file in DriverStore ==='
Get-ChildItem 'C:\Windows\System32\DriverStore\FileRepository\qcdx8250.inf_arm64_*\qcdxkm8250.sys' | ForEach-Object { $_.FullName + ' sha1=' + (Get-FileHash -Algorithm SHA1 $_.FullName).Hash }
'=== boot ==='
'LastBoot=' + (Get-CimInstance Win32_OperatingSystem).LastBootUpTime
'=== gpu-arm.ps1 present ==='
Test-Path 'C:\elish\gpu\gpu-arm.ps1'
