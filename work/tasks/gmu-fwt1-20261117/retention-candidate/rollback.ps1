$ErrorActionPreference='Stop'
$dir=$PSScriptRoot
if ((Get-FileHash (Join-Path $dir 'switch.ps1') -Algorithm SHA256).Hash -ne 'ca7a5f6235a7acd1b416480ea0a92e724a084f6d1143b3a7f305b32962d48581') { throw 'Switch script changed' }
& powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $dir 'autostart-prep.ps1') -Cancel
if ($LASTEXITCODE -ne 0) { throw 'Cancel failed' }
& powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $dir 'switch.ps1') -Mode Rollback -Source (Join-Path $dir 'p1x.sys')
if ($LASTEXITCODE -ne 0) { throw 'Rollback refused' }
& shutdown.exe /r /t 5
if ($LASTEXITCODE -ne 0) { throw 'Shutdown failed' }
'ROLLBACK_SHUTDOWN_SCHEDULED'
