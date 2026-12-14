param(
    [string]$ScriptPath,
    [int]$WaitSec = 30
)
$act = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$ScriptPath`""
$pr = New-ScheduledTaskPrincipal -UserId 'user' -LogonType Interactive
$cfg = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
Register-ScheduledTask -TaskName 'elish\TestFo2' -Action $act -Principal $pr -Settings $cfg -Force | Out-Null
Start-ScheduledTask -TaskName 'elish\TestFo2'
Start-Sleep -Seconds $WaitSec
Get-Content C:\elish\fo2_test.log -ErrorAction SilentlyContinue
