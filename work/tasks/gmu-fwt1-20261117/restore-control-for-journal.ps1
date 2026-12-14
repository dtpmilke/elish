$ErrorActionPreference='Stop'
$dir='C:\elish\pkg\fwt4-control'
if((Get-FileHash "$dir\switch.ps1" -Algorithm SHA256).Hash -ne '364e656ede4a3f3963985d3831302f8ff0e6b5c7115f1d348dd4157cb8428001'){throw 'Control switch changed'}
& powershell.exe -NoProfile -ExecutionPolicy Bypass -File "$dir\switch.ps1" -Mode Rollback -Source "$dir\p1x.sys"
if($LASTEXITCODE -ne 0){throw 'Control rollback refused'}
'P1X_RESTORED_SERVICE_BOOT_CONTINUES_GPU_STOPPED'
