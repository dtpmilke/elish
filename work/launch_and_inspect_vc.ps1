taskkill /F /IM gta-vc.exe 2>$null

$act = New-ScheduledTaskAction -Execute 'cmd.exe' -Argument '/c "cd /d C:\Games\GTAVC\GTA Vice City && gta-vc.exe"'
$pr = New-ScheduledTaskPrincipal -UserId 'user' -LogonType Interactive
Register-ScheduledTask -TaskName 'run_vc' -Action $act -Principal $pr -Force | Out-Null
Start-ScheduledTask -TaskName 'run_vc'

Start-Sleep -Seconds 5

$procs = Get-Process | Where-Object { $_.ProcessName -like '*gta*' }
if ($procs) {
    Write-Host "GTA process found:"
    $procs | Format-Table Id, ProcessName, MainWindowTitle, WorkingSet64 -AutoSize
} else {
    Write-Host "GTA process not found after 5s."
}

powershell -ExecutionPolicy Bypass -File C:\elish\capture_screen.ps1
