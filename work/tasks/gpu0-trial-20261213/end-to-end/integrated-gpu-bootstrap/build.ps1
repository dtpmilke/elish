$ErrorActionPreference='Stop'
$PSNativeCommandUseErrorActionPreference=$true
Push-Location $PSScriptRoot
try {
 & clang.exe --target=aarch64-pc-windows-msvc -ffreestanding -O2 -std=c17 -Wall -Wextra -Werror -I../native-power -I../host-rpmh -I../native-ddr-arbiter -c gpu_bootstrap.c -o gpu_bootstrap.arm64.obj
 $dev='C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\Common7\Tools\VsDevCmd.bat'
 & cmd.exe /d /c ('call "'+$dev+'" -no_logo -arch=x64 -host_arch=x64 && cl /nologo /std:c17 /W4 /WX /O2 /I..\native-power /I..\host-rpmh /I..\native-ddr-arbiter gpu_bootstrap.c ..\native-power\elish_power_seq.c ..\host-rpmh\rpmh_boot.c ..\native-ddr-arbiter\ddr_owner.c test_bootstrap.c /Fetest_bootstrap.exe && test_bootstrap.exe')
 (Get-FileHash -LiteralPath '.\gpu_bootstrap.arm64.obj').Hash
} finally {Pop-Location}
