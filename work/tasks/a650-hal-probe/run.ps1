$ErrorActionPreference='Stop'
Set-Location $PSScriptRoot
$kit='C:\Program Files (x86)\Windows Kits\10'
$ver='10.0.26100.0'
$vs='C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\Common7\Tools\VsDevCmd.bat'
$libs="$kit\Lib\$ver\km\arm64"
$inc="$kit\Include\$ver"
$common='/nologo /std:c11 /W4 /WX /external:W0 /external:I"{0}\km" /external:I"{0}\shared" /external:I"{0}\um"' -f $inc
$hostCmd='call "{0}" -arch=x64 -host_arch=x64 && cl.exe {1} /D_AMD64_ test.c /Fe:test.exe && test.exe' -f $vs,$common
& cmd.exe /d /c $hostCmd
if($LASTEXITCODE){throw 'x64 tests'}
$armCmd='call "{0}" -arch=arm64 -host_arch=x64 && cl.exe {1} /D_ARM64_ /kernel /GS /O2 /Zl /c /analyze /analyze:external- probe.c && link.exe /nologo /driver /subsystem:native,10.0 /entry:GsDriverEntry /machine:arm64 /nodefaultlib /release /opt:ref /map:probe.map /out:ElishHalProbe.sys probe.obj "{2}\ntoskrnl.lib" "{2}\hal.lib" "{2}\bufferoverflowfastfailk.lib" "{2}\libcntpr.lib"' -f $vs,$common,$libs
& cmd.exe /d /c $armCmd
if($LASTEXITCODE){throw 'ARM64 build'}
& "$kit\bin\$ver\x64\ApiValidator.exe" "-BinaryPath:$PSScriptRoot\ElishHalProbe.sys" "-SupportedApiXmlFiles:$kit\build\$ver\universalDDIs\arm64\UniversalDDIs.xml" -StrictCompliance:true
if($LASTEXITCODE){throw 'ApiValidator'}
$pe=& llvm-readobj --file-header --coff-imports ElishHalProbe.sys
$pe | Set-Content imports.log
$body=$pe -join [Environment]::NewLine
if($LASTEXITCODE -or $body -notmatch 'IMAGE_FILE_MACHINE_ARM64' -or $body -notmatch 'IoGetIommuInterfaceEx' -or $body -notmatch 'EtwWrite' -or $body -match 'IoAttachDevice|IoCreateDevice|MapIoSpace|ZwSetValue|IoCallDriver|ZwWriteFile'){throw 'imports'}
"PASS ARM64 /analyze ApiValidator imports SHA256=$((Get-FileHash ElishHalProbe.sys).Hash)"
