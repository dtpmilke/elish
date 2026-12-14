$pr = New-ScheduledTaskPrincipal -UserId 'user' -LogonType Interactive
$cfg = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries

$act = New-ScheduledTaskAction -Execute 'cmd.exe' -Argument '/c C:\Windows\SysWOW64\WindowsPowerShell\v1.0\powershell.exe -NoProfile -ExecutionPolicy Bypass -File C:\elish\d3d9_probe.ps1 > C:\elish\d3d9_out.txt 2>&1'
Register-ScheduledTask -TaskName 'd3d9_probe' -Action $act -Principal $pr -Settings $cfg -Force | Out-Null
Start-ScheduledTask -TaskName 'd3d9_probe'

for ($i = 0; $i -lt 20; $i++) {
    Start-Sleep -Seconds 1
    if ((Get-ScheduledTask -TaskName 'd3d9_probe').State -eq 'Ready') { break }
}
Unregister-ScheduledTask -TaskName 'd3d9_probe' -Confirm:$false -EA SilentlyContinue | Out-Null

Write-Host "=== d3d9_out.txt ==="
if (Test-Path C:\elish\d3d9_out.txt) { Get-Content C:\elish\d3d9_out.txt }
Write-Host "=== d3d9_probe.txt ==="
if (Test-Path C:\elish\d3d9_probe.txt) { Get-Content C:\elish\d3d9_probe.txt }
Write-Host "=== wm readme ==="
Get-Content C:\Games\wm_tmp\readme.md | Select-Object -First 25
