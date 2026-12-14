$ErrorActionPreference='Stop'
$dir=$PSScriptRoot
if ((Get-FileHash (Join-Path $dir 'switch.ps1') -Algorithm SHA256).Hash -ne 'a1f0e1e944b37c4aec770ae3f336c58c5347dd9c56bee11230de1ed6f03b1a94') { throw 'Switch script changed' }
& powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $dir 'autostart-prep.ps1') -Cancel
if ($LASTEXITCODE -ne 0) { throw 'Cancel failed' }
& powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $dir 'switch.ps1') -Mode Rollback -Source (Join-Path $dir 'p1x.sys')
if ($LASTEXITCODE -ne 0) { throw 'Rollback refused' }
& shutdown.exe /r /t 5
if ($LASTEXITCODE -ne 0) { throw 'Shutdown failed' }
'ROLLBACK_SHUTDOWN_SCHEDULED'
