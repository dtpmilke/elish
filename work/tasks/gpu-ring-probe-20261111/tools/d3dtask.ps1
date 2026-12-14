# d3dtask.ps1 - запускает d3dtest.ps1 как одноразовую задачу планировщика (SYSTEM), независимо от SSH-сессии. Лог теста: C:\elish\gpu\d3dtest.log
param([int]$Runs = 1, [int]$PauseSec = 4, [int]$Mode = 0)
$tn = 'elish-d3dtest'
$cmd = "powershell.exe -NoProfile -ExecutionPolicy Bypass -File C:\elish\gpu\d3dtest.ps1 -Runs $Runs -PauseSec $PauseSec -Mode $Mode"
$act = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument "-NoProfile -ExecutionPolicy Bypass -File C:\elish\gpu\d3dtest.ps1 -Runs $Runs -PauseSec $PauseSec -Mode $Mode"
$pr = New-ScheduledTaskPrincipal -UserId 'SYSTEM' -RunLevel Highest
Unregister-ScheduledTask -TaskName $tn -Confirm:$false -ErrorAction SilentlyContinue
Register-ScheduledTask -TaskName $tn -Action $act -Principal $pr -Force | Out-Null
Start-ScheduledTask -TaskName $tn
'task started ' + (Get-Date -f s) + ' : ' + $cmd
