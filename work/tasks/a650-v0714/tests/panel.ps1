$ErrorActionPreference='Stop'
$tools='C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\Common7\Tools\VsDevCmd.bat'
$inc='C:\Program Files (x86)\Windows Kits\10\Include\10.0.26100.0'
Push-Location -LiteralPath $PSScriptRoot
try {
    $command='call "{0}" -arch=x64 -host_arch=x64 && cl.exe /nologo /std:c11 /O2 /W4 /WX /D_AMD64_ /external:W0 /external:I"{1}\km" /external:I"{1}\shared" /external:I"{1}\um" panel_stress.c /Fe:panel_stress.exe' -f $tools,$inc
    & cmd.exe /d /s /c $command
    if ($LASTEXITCODE) {throw 'panel compile failed'}
    & ./panel_stress.exe
    if ($LASTEXITCODE) {throw 'panel stress failed'}
} finally {Pop-Location}
