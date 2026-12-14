$ErrorActionPreference='Stop'
$root='C:\Program Files (x86)\Windows Kits\10'
$inc=Join-Path $root 'Include\10.0.26100.0'
$wdf=Join-Path $root 'Include\wdf\kmdf\1.33'
$dev='C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\Common7\Tools\VsDevCmd.bat'
$src=Join-Path $PSScriptRoot 'elish_qcsmmu_query.c'
$obj=Join-Path $PSScriptRoot 'elish_qcsmmu_query.arm64.obj'
$line='call "'+$dev+'" -no_logo -arch=arm64 -host_arch=x64 && cl /nologo /std:c11 /c /kernel /W4 /WX /GS /O2 /Zl /analyze /analyze:external- /external:W0 /D_ARM64_ /external:I"'+$inc+'\km" /external:I"'+$inc+'\shared" /external:I"'+$inc+'\um" /external:I"'+$wdf+'" /Fo"'+$obj+'" "'+$src+'"'
& cmd.exe /d /c $line
if($LASTEXITCODE){throw 'Windows WDK build failed'}
(Get-FileHash -LiteralPath $obj).Hash
