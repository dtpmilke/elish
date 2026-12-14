$ErrorActionPreference='Stop'
Push-Location $PSScriptRoot
try {
 & clang.exe --target=aarch64-pc-windows-msvc -ffreestanding -std=c17 -O2 -Wall -Wextra -Werror -c .\elish_power_seq.c -o .\elish_power_seq.arm64.obj
 if($LASTEXITCODE){throw 'ARM64 compile failed'}
 $dev='C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\Common7\Tools\VsDevCmd.bat'
 $line='call "'+$dev+'" -no_logo -arch=x64 -host_arch=x64 && cl /nologo /std:c17 /W4 /WX /O2 elish_power_seq.c test_power.c /Fetest_power.exe && test_power.exe'
 & cmd.exe /d /c $line
 if($LASTEXITCODE){throw 'Tests failed'}
 Get-FileHash .\elish_power_seq.arm64.obj | Select -ExpandProperty Hash
}finally {Pop-Location}
