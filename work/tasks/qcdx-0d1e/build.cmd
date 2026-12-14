@echo off
setlocal
cd /d "%~dp0"
call "C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\Common7\Tools\VsDevCmd.bat" -arch=arm64 -host_arch=x64 >nul || exit /b 1
cl /nologo /std:c11 /W4 /WX /MT /O2 select.c setupapi.lib cfgmgr32.lib newdev.lib /Fe:gpu-choice.exe
