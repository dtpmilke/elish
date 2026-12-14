$ErrorActionPreference='Stop'
$dir=$PSScriptRoot
if ((Get-FileHash (Join-Path $dir 'switch.ps1') -Algorithm SHA256).Hash -ne 'a1f0e1e944b37c4aec770ae3f336c58c5347dd9c56bee11230de1ed6f03b1a94') { throw 'Switch script changed' }
if ((Get-FileHash (Join-Path $dir 'autostart-prep.ps1') -Algorithm SHA256).Hash -ne '590bf68f9bcf73e76eb8b00c42bb0ad668bd00b2021ec56edc2db2f525ddff00') { throw 'Prep script changed' }
& powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $dir 'switch.ps1') -Mode Apply -Source (Join-Path $dir 'qcdxkm8250.signed.sys')
if ($LASTEXITCODE -ne 0) { throw 'Apply refused' }
'APPLY_VERIFIED'
