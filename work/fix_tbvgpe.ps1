New-Item -Path 'HKCU:\SOFTWARE\Microsoft\Avalon.Graphics' -Force | Out-Null
Set-ItemProperty -Path 'HKCU:\SOFTWARE\Microsoft\Avalon.Graphics' -Name 'DisableHWAcceleration' -Value 1 -Type DWord

$ws = New-Object -ComObject WScript.Shell
$lnk = $ws.CreateShortcut('C:\Users\user\Desktop\Gamepad.lnk')
$lnk.TargetPath = 'powershell.exe'
$lnk.Arguments = '-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File C:\elish\start_gamepad.ps1'
$lnk.IconLocation = 'C:\elish\TBVGPE\Assets\Icons\tbvgpe.ico'
$lnk.Save()

$pr = New-ScheduledTaskPrincipal -UserId 'user' -LogonType Interactive
$cfg = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -MultipleInstances Parallel
$act = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument '-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File C:\elish\start_gamepad.ps1'
Register-ScheduledTask -TaskName 'start_tb' -Action $act -Principal $pr -Settings $cfg -Force | Out-Null
Start-ScheduledTask -TaskName 'start_tb'
Start-Sleep -Seconds 3
Unregister-ScheduledTask -TaskName 'start_tb' -Confirm:$false -EA SilentlyContinue

Get-Process TBVGPE, FlatOut2 -EA SilentlyContinue | Select-Object ProcessName, Id, Responding | Format-Table -AutoSize

$act2 = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument '-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File C:\elish\cap_live.ps1'
Register-ScheduledTask -TaskName 'cap_live_task' -Action $act2 -Principal $pr -Settings $cfg -Force | Out-Null
Start-ScheduledTask -TaskName 'cap_live_task'
Start-Sleep -Seconds 2
Unregister-ScheduledTask -TaskName 'cap_live_task' -Confirm:$false -EA SilentlyContinue
