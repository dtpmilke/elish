$ErrorActionPreference = 'Stop'
$vsdev = 'C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\Common7\Tools\VsDevCmd.bat'
$inc = 'C:\Program Files (x86)\Windows Kits\10\Include\10.0.26100.0'
$compile = 'call "{0}" -arch=arm64 -host_arch=x64 && cl.exe /nologo /std:c11 /wd5103 /D_ARM64_ /I"{1}\km" /I"{1}\shared" /I"{1}\um" /c /FA /Falayout.asm layout.c' -f $vsdev, $inc
Push-Location $PSScriptRoot
try {
    cmd.exe /d /c $compile
    if ($LASTEXITCODE) { throw "WDK compile failed" }
    Select-String -Path layout.asm -Pattern 'DCD|DCW|layout ' | Select-Object -First 10
} finally { Pop-Location }
