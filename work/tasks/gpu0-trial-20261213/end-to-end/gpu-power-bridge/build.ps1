$ErrorActionPreference='Stop'
Push-Location $PSScriptRoot
try {
  Copy-Item -LiteralPath '..\native-bw\expected-archive.bin' -Destination '.\expected-archive.bin' -Force
  $args64=@('--target=aarch64-pc-windows-msvc','-ffreestanding','-std=c17','-O2','-Wall','-Wextra','-Werror','-I../native-power','-I../gpu-icb-lease','-c','gpu_power_bridge.c','-o','gpu_power_bridge.arm64.obj')
  & clang.exe @args64
  if($LASTEXITCODE){throw 'ARM64 compile failed'}
  $dev='C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\Common7\Tools\VsDevCmd.bat'
  $cmd='call "'+$dev+'" -no_logo -arch=x64 -host_arch=x64 && cl /nologo /std:c17 /W4 /WX /O2 /D_CRT_SECURE_NO_WARNINGS /I..\native-power /I..\gpu-icb-lease gpu_power_bridge.c ..\native-power\elish_power_seq.c ..\gpu-icb-lease\elish_gpu_icb_lease.c test_bridge.c /Fetest_bridge.exe && test_bridge.exe'
  & cmd.exe /d /c $cmd
  if($LASTEXITCODE){throw 'Host tests failed'}
  (Get-FileHash -LiteralPath '.\gpu_power_bridge.arm64.obj').Hash
} finally {Pop-Location}
