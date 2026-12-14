# nokd-prep.ps1 — на загрузке под kd: (1) показ BSOD без автоперезагрузки, (2) снимок изменений Windows после 2026-11-08.
# Запуск: ssh ... "powershell -NoProfile -ExecutionPolicy Bypass -File C:\elish\nokd-prep.ps1" > out
$ErrorActionPreference = 'Continue'
$cc = 'HKLM:\SYSTEM\CurrentControlSet\Control\CrashControl'
"== CrashControl BEFORE"; Get-ItemProperty $cc | Select-Object AutoReboot, CrashDumpEnabled, DisplayParameters | Format-List
Set-ItemProperty $cc -Name AutoReboot -Value 0 -Type DWord
Set-ItemProperty $cc -Name DisplayParameters -Value 1 -Type DWord
"== CrashControl AFTER"; Get-ItemProperty $cc | Select-Object AutoReboot, CrashDumpEnabled, DisplayParameters | Format-List
"== drivers changed since 2026-11-08"
Get-ChildItem C:\Windows\System32\drivers -File | Where-Object { $_.LastWriteTime -gt [datetime]'2026-11-08' } |
  Sort-Object LastWriteTime | ForEach-Object { "{0:yyyy-MM-dd HH:mm} {1} {2}" -f $_.LastWriteTime, $_.Name, (Get-FileHash $_.FullName -Algorithm SHA1).Hash.Substring(0,8) }
"== DriverStore dirs since 2026-11-08"
Get-ChildItem C:\Windows\System32\DriverStore\FileRepository -Directory | Where-Object { $_.LastWriteTime -gt [datetime]'2026-11-08' } |
  Sort-Object LastWriteTime | ForEach-Object { "{0:yyyy-MM-dd HH:mm} {1}" -f $_.LastWriteTime, $_.Name }
"== non-Microsoft kernel services (Start, State)"
Get-CimInstance Win32_SystemDriver | Where-Object { $_.PathName -notmatch '\\(Microsoft|Windows)\\' -and $_.PathName -match 'elish|qc|nvt|qcom' -or $_.Name -match '^elish' } |
  Sort-Object Name | ForEach-Object { "{0,-24} {1,-8} {2,-8} {3}" -f $_.Name, $_.StartMode, $_.State, $_.PathName }
"== services with elish in name (registry Start)"
Get-ChildItem HKLM:\SYSTEM\CurrentControlSet\Services | Where-Object { $_.PSChildName -match 'elish|QCDX|qcdx' } |
  ForEach-Object { $p = Get-ItemProperty $_.PSPath; "{0,-24} Start={1} Type={2} Img={3}" -f $_.PSChildName, $p.Start, $p.Type, $p.ImagePath }
"== scheduled tasks (non-Microsoft)"
Get-ScheduledTask | Where-Object { $_.TaskPath -notlike '\Microsoft\*' } | ForEach-Object { "{0}{1} {2}" -f $_.TaskPath, $_.TaskName, $_.State }
"== USB/QCOM0597"
Get-PnpDevice -InstanceId 'ACPI\QCOM0597*' -ErrorAction SilentlyContinue | Format-Table -AutoSize Status, Problem, InstanceId, FriendlyName
"== BCD debug view (may fail)"; bcdedit /enum '{current}' 2>&1 | Select-String -Pattern 'debug|description'
"== uptime"; (Get-Date) - (Get-CimInstance Win32_OperatingSystem).LastBootUpTime
