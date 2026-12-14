$pr = New-ScheduledTaskPrincipal -UserId 'user' -LogonType Interactive
$cfg = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -MultipleInstances Parallel

$act = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument '-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File C:\elish\click_fo2_ok.ps1'
Register-ScheduledTask -TaskName 'click_ok' -Action $act -Principal $pr -Settings $cfg -Force | Out-Null
Start-ScheduledTask -TaskName 'click_ok'
Start-Sleep -Seconds 5
Unregister-ScheduledTask -TaskName 'click_ok' -Confirm:$false -EA SilentlyContinue

if (-not (Get-Process TBVGPE -EA SilentlyContinue)) {
  $actTb = New-ScheduledTaskAction -Execute 'C:\elish\TBVGPE\TBVGPE.exe' -WorkingDirectory 'C:\elish\TBVGPE'
  Register-ScheduledTask -TaskName 'start_tb' -Action $actTb -Principal $pr -Settings $cfg -Force | Out-Null
  Start-ScheduledTask -TaskName 'start_tb'
  Start-Sleep -Seconds 3
  Unregister-ScheduledTask -TaskName 'start_tb' -Confirm:$false -EA SilentlyContinue
}

Get-Process FlatOut2, TBVGPE -EA SilentlyContinue | Select-Object ProcessName, Id, MainWindowTitle, ProcessorAffinity, PriorityClass | Format-Table -AutoSize

$act2 = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument '-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File C:\elish\cap_live.ps1'
Register-ScheduledTask -TaskName 'cap_live_task' -Action $act2 -Principal $pr -Settings $cfg -Force | Out-Null
Start-ScheduledTask -TaskName 'cap_live_task'
Start-Sleep -Seconds 2
Unregister-ScheduledTask -TaskName 'cap_live_task' -Confirm:$false -EA SilentlyContinue
