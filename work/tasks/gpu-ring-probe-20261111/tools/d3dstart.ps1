# d3dstart.ps1 - запускает d3dtest.ps1 отдельным скрытым процессом (не зависит от SSH-сессии), лог теста: C:\elish\gpu\d3dtest.log
param([int]$Runs = 1, [int]$PauseSec = 4)
Start-Process -FilePath powershell -WindowStyle Hidden -ArgumentList '-NoProfile','-ExecutionPolicy','Bypass','-File','C:\elish\gpu\d3dtest.ps1','-Runs',$Runs,'-PauseSec',$PauseSec
'started ' + (Get-Date -f s)
