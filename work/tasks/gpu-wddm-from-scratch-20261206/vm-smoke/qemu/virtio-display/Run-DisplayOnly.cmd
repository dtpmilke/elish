@echo off
%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe -STA -NoProfile -ExecutionPolicy Bypass -File C:\ElishQemuSmoke\Guest-DisplayOnly.ps1 >C:\ElishQemuSmoke\virtio-display.log 2>&1
mode COM2: BAUD=115200 PARITY=N DATA=8 STOP=1 >nul 2>nul
if not errorlevel 1 type C:\ElishQemuSmoke\virtio-display.log > COM2
exit /b 0
