$ErrorActionPreference='Stop'
$dir=$PSScriptRoot
if ((Get-FileHash (Join-Path $dir 'switch.ps1') -Algorithm SHA256).Hash -ne '364e656ede4a3f3963985d3831302f8ff0e6b5c7115f1d348dd4157cb8428001') { throw 'Switch script changed' }
if ((Get-FileHash (Join-Path $dir 'autostart-prep.ps1') -Algorithm SHA256).Hash -ne '17b3b61eefd776ca8a0c54728b3f677b6c906bc0be40905cd88dc39426f2cdc0') { throw 'Prep script changed' }
& powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $dir 'switch.ps1') -Mode Apply -Source (Join-Path $dir 'qcdxkm8250.signed.sys')
if ($LASTEXITCODE -ne 0) { throw 'Apply refused' }
'APPLY_VERIFIED'
