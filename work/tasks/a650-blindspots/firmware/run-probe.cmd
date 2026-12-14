@echo off
setlocal
pushd "%~dp0"
set "firmware_probe_src=%~1"
if not defined firmware_probe_src set "firmware_probe_src=..\..\a650-v07\src"
set "firmware_probe_out=build-baseline"
if "%~2"=="--fixed" set "firmware_probe_out=build-fixed"
if not exist "%firmware_probe_out%" mkdir "%firmware_probe_out%"
call "C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\Common7\Tools\VsDevCmd.bat" -no_logo -arch=x64 -host_arch=x64
if errorlevel 1 exit /b 1
cl.exe /nologo /std:c11 /W4 /WX /I"%firmware_probe_src%" /Fo"%firmware_probe_out%\\" /Fe:"%firmware_probe_out%\probe.exe" probe.c "%firmware_probe_src%\a650_render.c" "%firmware_probe_src%\a650_gmu_fw.c" "%firmware_probe_src%\a6xx_hw.c"
if errorlevel 1 exit /b 1
"%firmware_probe_out%\probe.exe" %2
exit /b %errorlevel%
