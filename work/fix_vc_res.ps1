$ErrorActionPreference = 'Continue'
$vcDir = "C:\Games\GTAVC\GTA Vice City"
$pr = New-ScheduledTaskPrincipal -UserId 'user' -LogonType Interactive
$cfg = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -MultipleInstances Parallel

Write-Host "=== Full GTAVC.WidescreenFix.ini ==="
Get-Content "$vcDir\scripts\GTAVC.WidescreenFix.ini"

Write-Host "=== Setting HIGHDPIAWARE and testing ==="
Stop-ScheduledTask -TaskName 'run_vc' -EA SilentlyContinue
taskkill /F /IM gta-vc.exe 2>$null | Out-Null
Start-Sleep -Milliseconds 500

reg add "HKCU\Software\Microsoft\Windows NT\CurrentVersion\AppCompatFlags\Layers" /v "$vcDir\gta-vc.exe" /d "~ HIGHDPIAWARE" /f | Out-Null

$act = New-ScheduledTaskAction -Execute 'cmd.exe' -Argument "/c `"cd /d `"$vcDir`" && gta-vc.exe`""
Register-ScheduledTask -TaskName 'run_vc' -Action $act -Principal $pr -Settings $cfg -Force | Out-Null
Start-ScheduledTask -TaskName 'run_vc'
Start-Sleep -Seconds 6

$actSpy = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument '-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File C:\elish\spy_vc.ps1'
Register-ScheduledTask -TaskName 'spy_vc' -Action $actSpy -Principal $pr -Settings $cfg -Force | Out-Null
Start-ScheduledTask -TaskName 'spy_vc'
Start-Sleep -Seconds 3
Unregister-ScheduledTask -TaskName 'spy_vc' -Confirm:$false -EA SilentlyContinue | Out-Null

$p = Get-Process -Name 'gta-vc' -EA SilentlyContinue
if ($p) {
    Write-Host "GTA: PID=$($p.Id) RAM=$([math]::Round($p.WorkingSet64/1MB))MB CPU=$([math]::Round($p.CPU,2))s Title='$($p.MainWindowTitle)'"
} else {
    Write-Host "GTA: NOT RUNNING"
}
Write-Host "=== Windows after HIGHDPIAWARE ==="
if (Test-Path C:\elish\vc_windows.txt) { Get-Content C:\elish\vc_windows.txt }
