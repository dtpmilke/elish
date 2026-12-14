$ErrorActionPreference='Stop'
Push-Location $PSScriptRoot
try{
 $src=Join-Path (Split-Path $PSScriptRoot) 'native-bw\expected-archive.bin'
 Copy-Item -LiteralPath $src -Destination '.\expected-archive.bin' -Force
 & clang.exe --target=aarch64-pc-windows-msvc -ffreestanding -std=c17 -O2 -Wall -Wextra -Werror -c .\elish_gpu_icb_lease.c -o .\elish_gpu_icb_lease.arm64.obj
 if($LASTEXITCODE){throw 'ARM64 compile failed'}
 $dev='C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\Common7\Tools\VsDevCmd.bat'
 $cmd='call "'+$dev+'" -no_logo -arch=x64 -host_arch=x64 && cl /nologo /std:c17 /W4 /WX /O2 /D_CRT_SECURE_NO_WARNINGS elish_gpu_icb_lease.c test.c /Fetest.exe && test.exe'
 & cmd.exe /d /c $cmd
 if($LASTEXITCODE){throw 'Test failed'}
 (Get-FileHash .\elish_gpu_icb_lease.arm64.obj).Hash
}finally{Pop-Location}
