# r1-snap.ps1 — ТОЛЬКО ЧТЕНИЕ: состояние QCDX/GPU0/сторожа (по CODEX-WATCHDOG.md).
'--- sc query QCDX'; sc.exe query QCDX
'--- Start'; (Get-ItemProperty -LiteralPath HKLM:\SYSTEM\CurrentControlSet\Services\QCDX -Name Start).Start
'--- GPU0'; Get-PnpDevice -EA SilentlyContinue | ? { $_.InstanceId -like '*DEV_253A*' } | ft InstanceId, Status, Problem -AutoSize
'--- video'; Get-CimInstance Win32_VideoController | ft Name, Status, DriverVersion -AutoSize
'--- watchdog task'; Get-ScheduledTask -TaskName elish-gpu-wd -EA SilentlyContinue | Select-Object State | ft -AutoSize
Get-ScheduledTaskInfo -TaskName elish-gpu-wd -EA SilentlyContinue | Select-Object LastRunTime, LastTaskResult | ft -AutoSize
'--- watchdog sha1'; (Get-FileHash -Algorithm SHA1 -LiteralPath C:\elish\gpu\gpu-watchdog.ps1 -EA SilentlyContinue).Hash
'--- flags'; Get-Item -LiteralPath C:\elish\gpu\armed,C:\elish\gpu\gpu-ok -EA SilentlyContinue | Select-Object Name, LastWriteTime | ft -AutoSize
'--- log tail'; Get-Content -LiteralPath C:\elish\gpu\log.txt -Tail 12 -EA SilentlyContinue
'--- uptime'; ((Get-Date) - (Get-CimInstance Win32_OperatingSystem).LastBootUpTime).TotalSeconds
