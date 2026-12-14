@echo off
setlocal
pushd "%~dp0" || exit /b 1
if not exist build mkdir build || exit /b 1
pushd build || exit /b 1
set "TEMP=%CD%"
set "TMP=%CD%"
set "src=..\..\..\a650-v06\src"
clang -Wall -Wextra -Werror -std=c11 ..\test_v06.c "%src%\a650_render.c" "%src%\a650_gmu_fw.c" "%src%\a6xx_hw.c" -o test_v06.exe || exit /b 1
test_v06.exe
exit /b %errorlevel%
