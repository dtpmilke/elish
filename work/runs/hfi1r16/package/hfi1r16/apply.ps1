$ErrorActionPreference='Stop'
$dir=$PSScriptRoot
if ((Get-FileHash (Join-Path $dir 'switch.ps1') -Algorithm SHA256).Hash -ne '3a7f589a9f4bb602a2e62c1ab466c6d3e2baf52bbd46e825755de3f278733211') { throw 'Switch script changed' }
if ((Get-FileHash (Join-Path $dir 'autostart-prep.ps1') -Algorithm SHA256).Hash -ne '577f60a2829c84e23a9ef92d55bc7bb3b9ffc4d36295585ecf147baca14567b6') { throw 'Prep script changed' }
& powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $dir 'switch.ps1') -Mode Apply -Source (Join-Path $dir 'qcdxkm8250.signed.sys')
if ($LASTEXITCODE -ne 0) { throw 'Apply refused' }
'APPLY_VERIFIED'
