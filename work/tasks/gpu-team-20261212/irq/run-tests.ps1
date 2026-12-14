$ErrorActionPreference = 'Stop'
$vsdev = 'C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\Common7\Tools\VsDevCmd.bat'
$build = Join-Path $PSScriptRoot 'build'
$null = New-Item -ItemType Directory -Path $build -Force

Push-Location -LiteralPath $build
try {
    $hostCommand = 'call "{0}" -no_logo -arch=x64 -host_arch=x64 && cl.exe /nologo /std:c11 /W4 /WX /Fe:test_a650_irq.exe ..\a650_irq.c ..\test_a650_irq.c' -f $vsdev
    & cmd.exe /d /s /c $hostCommand
    if ($LASTEXITCODE -ne 0) { throw "x64 build failed: $LASTEXITCODE" }

    & .\test_a650_irq.exe
    if ($LASTEXITCODE -ne 0) { throw "x64 tests failed: $LASTEXITCODE" }

    $armCommand = 'call "{0}" -no_logo -arch=arm64 -host_arch=x64 && cl.exe /nologo /std:c11 /kernel /W4 /WX /c /Fo:a650_irq.arm64.obj ..\a650_irq.c' -f $vsdev
    & cmd.exe /d /s /c $armCommand
    if ($LASTEXITCODE -ne 0) { throw "ARM64 compile failed: $LASTEXITCODE" }
    Write-Output 'PASS ARM64 compile'
} finally {
    Pop-Location
}
