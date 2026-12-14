$tn = 'elish-modeflip'
$u = 'user'
$act = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument '-NoProfile -ExecutionPolicy Bypass -File C:\elish\gpu\modeflip.ps1'
$pr = New-ScheduledTaskPrincipal -UserId $u -LogonType Interactive -RunLevel Highest
Unregister-ScheduledTask -TaskName $tn -Confirm:$false -ErrorAction SilentlyContinue
Register-ScheduledTask -TaskName $tn -Action $act -Principal $pr -Force | Out-Null
Start-ScheduledTask -TaskName $tn
Write-Output "Started modeflip in Session 1"
Start-Sleep -Seconds 8
Get-Content C:\elish\gpu\modeflip.log -Tail 15
