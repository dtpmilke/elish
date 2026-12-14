$ErrorActionPreference='Stop'
$inc='C:\Program Files (x86)\Windows Kits\10\Include\10.0.26100.0'
$vs='C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\Common7\Tools\VsDevCmd.bat'
Push-Location $PSScriptRoot
try {
    $command='call "{0}" -arch=arm64 -host_arch=x64 && cl /nologo /std:c11 /W4 /WX /external:W0 /external:I"{1}\km" /external:I"{1}\shared" /D_ARM64_ /Zl /O2 /kernel /c layout.c && link.exe /dump /disasm layout.obj' -f $vs,$inc
    cmd.exe /d /c $command
    if($LASTEXITCODE){throw 'ARM64 MDL assertions failed'}
    "PASS ARM64 WDK 26100 MDL 30 StartVa 20 ByteCount 28 ByteOffset 2c PFN 8 page 1000 (hex)"
} finally {Pop-Location}
