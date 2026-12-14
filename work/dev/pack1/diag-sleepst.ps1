$ErrorActionPreference = 'Continue'
$cmd = "$env:SystemRoot\Temp\elishsleepst_system.cmd"; $done = "$env:SystemRoot\Temp\elishsleepst_system.done"
'cmd exists: ' + (Test-Path $cmd) + ' size ' + (Get-Item $cmd).Length
$o = cmd /c "schtasks /create /tn elishsleepst_setup /ru SYSTEM /sc once /st 23:59 /tr ""\""$cmd\"" install"" /f 2>&1"; $o
$o = cmd /c 'schtasks /run /tn elishsleepst_setup 2>&1'; $o
Start-Sleep 6
$o = cmd /c 'schtasks /query /tn elishsleepst_setup /v /fo list 2>&1'; ($o | Select-String 'Status|Last Result|Last Run|Task To Run|Run As') 
'done: ' + (Test-Path $done)
if (Test-Path $done) { Get-Content $done }
