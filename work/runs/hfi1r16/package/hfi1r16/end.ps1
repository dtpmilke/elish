$ErrorActionPreference='Stop'
if ((Get-FileHash -LiteralPath (Join-Path $PSScriptRoot 'autostart-prep.ps1') -Algorithm SHA256).Hash -ne '577f60a2829c84e23a9ef92d55bc7bb3b9ffc4d36295585ecf147baca14567b6') { throw 'Prep script changed' }
& powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot 'autostart-prep.ps1') -Cancel
if ($LASTEXITCODE -ne 0) { throw 'Cancel failed' }
& shutdown.exe /r /t 5
if ($LASTEXITCODE -ne 0) { throw 'Shutdown failed' }
'END_SHUTDOWN_SCHEDULED'
