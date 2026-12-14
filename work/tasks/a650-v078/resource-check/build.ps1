$ErrorActionPreference='Stop'
$tools='C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\Common7\Tools\VsDevCmd.bat'
Push-Location -LiteralPath $PSScriptRoot
try {
    foreach ($configuration in @('arm64','x64','control')) {
        $arch=if ($configuration -eq 'arm64') {'arm64'} else {'x64'}
        $define=if ($configuration -eq 'control') {'/DLOCAL_CONTROL'} else {''}
        $command='call "{0}" -arch={1} -host_arch=x64 && cl.exe /nologo /std:c11 /O2 /W4 /WX /MT /DUNICODE /D_UNICODE {2} /Fo:resources-{3}.obj /Fe:resources-{3}.exe capture.c cfgmgr32.lib advapi32.lib /link /Brepro' -f $tools,$arch,$define,$configuration
        & cmd.exe /d /s /c $command
        if ($LASTEXITCODE) {throw "Resource reader build failed for $configuration"}
    }
} finally {
    Pop-Location
}
