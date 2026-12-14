$ErrorActionPreference = 'Stop'
$tn = '\elish\WiFiPhase2c'
$tr = 'powershell.exe -NoProfile -ExecutionPolicy Bypass -File C:\elish\pkg\test_phase2c.ps1'
& schtasks.exe /Create /TN $tn /SC ONCE /ST 00:00 /RU SYSTEM /RL HIGHEST /F /TR $tr
& schtasks.exe /Run /TN $tn
Start-Sleep -Seconds 2
& schtasks.exe /Query /TN $tn /FO LIST
