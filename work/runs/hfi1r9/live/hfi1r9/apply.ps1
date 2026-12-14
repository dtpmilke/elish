$ErrorActionPreference='Stop'
$dir=$PSScriptRoot
if ((Get-FileHash (Join-Path $dir 'switch.ps1') -Algorithm SHA256).Hash -ne '0ceb26fb6dad014312820221eb74079a17f9bf8784d6766cb01b215fb7949237') { throw 'Switch script changed' }
if ((Get-FileHash (Join-Path $dir 'autostart-prep.ps1') -Algorithm SHA256).Hash -ne '91c2557176095b57644064383ab0b027dbedd955306d5ee85f14cd4b96ea3b4a') { throw 'Prep script changed' }
& powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $dir 'switch.ps1') -Mode Apply -Source (Join-Path $dir 'qcdxkm8250.signed.sys')
if ($LASTEXITCODE -ne 0) { throw 'Apply refused' }
'APPLY_VERIFIED'
