$ErrorActionPreference='Stop'
$d=$PSScriptRoot
Push-Location $d
try{
 & python .\fixtures.py
 if($LASTEXITCODE){throw 'Fixture generation failed'}
 $inc='C:\elish-pc\work\tasks\a650-v0715\src'
 & clang.exe --target=aarch64-pc-windows-msvc -ffreestanding -std=c17 -O2 -Wall -Wextra -Werror -I $inc -c .\a650_bw.c -o .\a650_bw.arm64.obj
 if($LASTEXITCODE){throw 'ARM64 failed'}
 $dev='C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\Common7\Tools\VsDevCmd.bat'
 $line='call "'+$dev+'" -no_logo -arch=x64 -host_arch=x64 && cl /nologo /std:c17 /W4 /WX /D_CRT_SECURE_NO_WARNINGS /O2 /I"'+$inc+'" a650_bw.c test_a650_bw.c /Fetest_a650_bw.exe && test_a650_bw.exe'
 & cmd.exe /d /c $line
 if($LASTEXITCODE){throw 'Native test failed'}
 Get-FileHash .\a650_bw.arm64.obj
}finally{Pop-Location}
