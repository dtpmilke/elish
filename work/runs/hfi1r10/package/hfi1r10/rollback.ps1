$ErrorActionPreference='Stop'
$dir=$PSScriptRoot
if ((Get-FileHash (Join-Path $dir 'switch.ps1') -Algorithm SHA256).Hash -ne 'f79d25e35d80dedd2d1bd7b989b895d6d2353fcfdc1deba84da40a39c0bd3c1e') { throw 'Switch script changed' }
& powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $dir 'autostart-prep.ps1') -Cancel
if ($LASTEXITCODE -ne 0) { throw 'Cancel failed' }
& powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $dir 'switch.ps1') -Mode Rollback -Source (Join-Path $dir 'qcdxkm8250.r9.sys')
if ($LASTEXITCODE -ne 0) { throw 'Rollback refused' }
& shutdown.exe /r /t 5
if ($LASTEXITCODE -ne 0) { throw 'Shutdown failed' }
'ROLLBACK_SHUTDOWN_SCHEDULED'
