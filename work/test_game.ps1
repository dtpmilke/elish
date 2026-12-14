taskkill /F /IM ac_client.exe 2>$null

$playCmd = @"
@echo off
cd /d C:\Games\AssaultCube
set MESA_GL_VERSION_OVERRIDE=2.1
set MESA_GLSL_VERSION_OVERRIDE=120
start "" bin_win32\ac_client.exe "--home=%USERPROFILE%\Documents\My Games\AssaultCube\v1.3" --init -t -w1280 -h800
"@
Set-Content -Path "C:\Games\AssaultCube\play.cmd" -Value $playCmd -Encoding ASCII

$action = New-ScheduledTaskAction -Execute 'cmd.exe' -Argument '/c C:\Games\AssaultCube\play.cmd'
$principal = New-ScheduledTaskPrincipal -UserId 'user' -LogonType Interactive
Register-ScheduledTask -TaskName 'run_game' -Action $action -Principal $principal -Force | Out-Null
Start-ScheduledTask -TaskName 'run_game'

Start-Sleep -Seconds 6

powershell -ExecutionPolicy Bypass -File C:\elish\capture_screen.ps1
