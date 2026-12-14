@echo off
setlocal
call "C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\Common7\Tools\VsDevCmd.bat" -arch=x64 -host_arch=x64 >nul || exit /b 1
if not exist "%~dp0build" mkdir "%~dp0build" || exit /b 1
pushd "%~dp0build" || exit /b 1
set "TEMP=%CD%"
set "TMP=%CD%"
set "inc=%ProgramFiles(x86)%\Windows Kits\10\Include\10.0.26100.0"
cl /nologo /std:c11 /W4 /WX /O1 /Gy /D_AMD64_ /external:W0 /external:I"%inc%\km" /external:I"%inc%\shared" /external:I"%inc%\um" ^
  ..\test_firmware.c ..\..\src\a650_gmu_fw.c ..\..\src\a650_windows_io.c ..\..\src\a650_gmu_domain.c ..\..\src\a650_hfi.c ^
  ..\..\src\ddr_owner.c ..\..\src\rpmh_boot.c /Fe:test_firmware.exe /link /OPT:REF || exit /b 1
test_firmware.exe "%~dp0..\..\..\dev\d6-gpu\a650_gmu.bin" "%~dp0..\render-only-arm64\a650_sqe.fw"
exit /b %errorlevel%
