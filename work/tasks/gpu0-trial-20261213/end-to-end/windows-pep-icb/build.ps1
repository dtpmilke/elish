$ErrorActionPreference='Stop'
$PSNativeCommandUseErrorActionPreference=$true
$root='C:\Program Files (x86)\Windows Kits\10'
$inc=Join-Path $root 'Include\10.0.26100.0'
$wdf=Join-Path $root 'Include\wdf\kmdf\1.33'
$dev='C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\Common7\Tools\VsDevCmd.bat'
Push-Location $PSScriptRoot
try {
 & clang.exe --target=aarch64-pc-windows-msvc -ffreestanding -O2 -std=c17 -Wall -Wextra -Werror -I../host-rpmh -c ../native-ddr-arbiter/ddr_owner.c -o ddr_owner.arm64.obj
 & clang.exe --target=aarch64-pc-windows-msvc -ffreestanding -O2 -std=c17 -Wall -Wextra -Werror -c ../host-rpmh/rpmh_boot.c -o rpmh_boot.arm64.obj
 $lead='call "'+$dev+'" -no_logo -arch=arm64 -host_arch=x64'
 $cmd=$lead+' && cl /nologo /std:c11 /c /kernel /W4 /WX /GS /O2 /Zl /analyze /analyze:external- /external:W0 /D_ARM64_ /external:I"'+$inc+'\km" /external:I"'+$inc+'\shared" /external:I"'+$inc+'\um" /external:I"'+$wdf+'" /I..\host-rpmh /I..\native-ddr-arbiter /Fopep_icb_gate.arm64.obj pep_icb_gate.c && lib /nologo /machine:arm64 /out:ElishAdrenoPlatform.arm64.lib pep_icb_gate.arm64.obj ddr_owner.arm64.obj rpmh_boot.arm64.obj'
 & cmd.exe /d /c $cmd
 (Get-FileHash -LiteralPath '.\ElishAdrenoPlatform.arm64.lib').Hash
} finally {Pop-Location}
