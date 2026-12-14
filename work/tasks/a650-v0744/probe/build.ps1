$ErrorActionPreference='Stop'
$kit='C:\Program Files (x86)\Windows Kits\10'
$v='10.0.26100.0'
$vs='C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\Common7\Tools\VsDevCmd.bat'
$flags='/nologo /std:c11 /W4 /WX /external:W0 /external:I"{0}\km" /external:I"{0}\shared" /external:I"{0}\um"' -f "$kit\Include\$v"
Push-Location $PSScriptRoot
try {
    $arm='call "{0}" -arch=arm64 -host_arch=x64 && cl {1} /D_ARM64_ /Zl /O2 /Gy /GS /kernel /analyze /analyze:external- /c probe.c && link.exe /nologo /driver /subsystem:native,10.0 /entry:GsDriverEntry /machine:arm64 /nodefaultlib /release /opt:ref /out:ElishMmu1.sys probe.obj /libpath:"{2}" ntoskrnl.lib hal.lib bufferoverflowfastfailk.lib libcntpr.lib && link.exe /dump /imports ElishMmu1.sys' -f $vs,$flags,"$kit\Lib\$v\km\arm64"
    cmd.exe /d /c $arm
    if($LASTEXITCODE){throw 'ARM64 failed'}
    & "$kit\bin\$v\x64\ApiValidator.exe" "-BinaryPath:$PSScriptRoot\ElishMmu1.sys" "-SupportedApiXmlFiles:$kit\build\$v\universalDDIs\arm64\UniversalDDIs.xml" -StrictCompliance:true
    if($LASTEXITCODE){throw 'ApiValidator failed'}
    $test='call "{0}" -arch=x64 -host_arch=x64 && cl {1} /D_AMD64_ test.c /Fe:test.exe && test.exe' -f $vs,$flags
    cmd.exe /d /c $test
    if($LASTEXITCODE){throw 'host tests failed'}
    "PASS ARM64 probe /analyze ApiValidator SHA256=$((Get-FileHash ElishMmu1.sys).Hash)"
} finally { Pop-Location }
