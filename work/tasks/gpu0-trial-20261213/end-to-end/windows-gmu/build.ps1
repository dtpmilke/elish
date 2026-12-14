$ErrorActionPreference='Stop'
$src=Join-Path $PSScriptRoot 'elish_gmu_wdk_map.c'
$out=Join-Path $PSScriptRoot 'elish_gmu_wdk_map.arm64.obj'
$inc='C:\Program Files (x86)\Windows Kits\10\Include\10.0.26100.0'
$project='C:\elish-pc\work\tasks\a650-v0715\src'
$dev='C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\Common7\Tools\VsDevCmd.bat'
$line='call "'+$dev+'" -no_logo -arch=arm64 -host_arch=x64 && cl /nologo /std:c11 /c /kernel /W4 /WX /GS /O2 /Zl /analyze /analyze:external- /external:W0 /D_ARM64_ /external:I"'+$inc+'\km" /external:I"'+$inc+'\shared" /external:I"'+$inc+'\um" /I"'+$project+'" /Fo"'+$out+'" "'+$src+'"'
& cmd.exe /d /c $line
if($LASTEXITCODE){throw 'ARM64 WDK compile failed'}
Get-FileHash $out | Select-Object -ExpandProperty Hash

