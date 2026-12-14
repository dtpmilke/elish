$ErrorActionPreference = 'Stop'
$tn = '\elish\WiFiPcieModes'
$tr = 'powershell.exe -NoProfile -ExecutionPolicy Bypass -File C:\elish\pkg\test_pcie_modes.ps1'
& schtasks.exe /Create /TN $tn /SC ONCE /ST 00:00 /RU SYSTEM /RL HIGHEST /F /TR $tr
& schtasks.exe /Run /TN $tn
Start-Sleep -Seconds 2
& schtasks.exe /Query /TN $tn /FO LIST
