$ErrorActionPreference='Stop'
$root=Split-Path $PSScriptRoot -Parent
$out=Join-Path $root 'apss-check'
[void][IO.Directory]::CreateDirectory($out)
$inc='C:\Program Files (x86)\Windows Kits\10\Include\10.0.26100.0'
$vs='C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\Common7\Tools\VsDevCmd.bat'
$flags='/nologo /std:c11 /W4 /WX /external:W0 /external:I"{0}\km" /external:I"{0}\shared" /external:I"{0}\um"' -f $inc
Push-Location $out
try {
    $hostBuild='call "{0}" -arch=x64 -host_arch=x64 && cl {1} /D_AMD64_ "{2}\test_apss_wdk.c" "{3}\src\rpmh_boot.c" "{3}\src\ddr_owner.c" "{3}\src\a650_gmu_domain.c" /Fe:test-apss.exe && test-apss.exe' -f $vs,$flags,$PSScriptRoot,$root
    $armBuild='call "{0}" -arch=arm64 -host_arch=x64 && cl {1} /D_ARM64_ /Zl /O2 /kernel /analyze /analyze:external- /c "{2}\src\elish_apss_wdk.c" /Fo:elish_apss_wdk.obj' -f $vs,$flags,$root
    cmd.exe /d /c $hostBuild
    if($LASTEXITCODE){throw 'APSS host tests failed'}
    cmd.exe /d /c $armBuild
    if($LASTEXITCODE){throw 'APSS ARM64 compile failed'}
    "PASS WDK ARM64 /analyze SHA256=$((Get-FileHash elish_apss_wdk.obj).Hash)"
} finally {
    Pop-Location
}
