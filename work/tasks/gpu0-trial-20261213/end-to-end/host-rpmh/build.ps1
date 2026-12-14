$ErrorActionPreference='Stop'
$PSNativeCommandUseErrorActionPreference=$true
Push-Location $PSScriptRoot
try{
 & clang.exe --target=aarch64-pc-windows-msvc -ffreestanding -O2 -std=c17 -Wall -Wextra -Werror -c rpmh_boot.c -o rpmh_boot.arm64.obj
 $dev='C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\Common7\Tools\VsDevCmd.bat'
 & cmd.exe /d /c ('call "'+$dev+'" -no_logo -arch=x64 -host_arch=x64 && cl /nologo /std:c17 /W4 /WX /O2 rpmh_boot.c test_boot.c /Fetest_boot.exe && test_boot.exe')
 (Get-FileHash -LiteralPath '.\rpmh_boot.arm64.obj').Hash
}finally{Pop-Location}
