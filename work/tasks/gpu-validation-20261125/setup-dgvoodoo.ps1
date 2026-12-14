$ErrorActionPreference = 'Stop'
$root = 'C:\Games\GPU-validation-20261125'
$dest = Join-Path $root 'dgvoodoo-stage'
$dll = 'C:\Games\dgVoodoo2\MS\x86\D3D9.dll'
$conf = 'C:\Games\FO2-warp-20261125\fl11-window-dgVoodoo.conf'
if (Get-Process -Name FlatOut2 -ErrorAction SilentlyContinue) { throw 'Close game before the independent test' }
if ((Get-FileHash -LiteralPath $dll).Hash -ne '060CB161EB7A0C608A520185F0B334DB325AD71D69016BC26060C9D5B9651F7D') { throw 'Wrapper differs from game' }
if ((Get-FileHash -LiteralPath $conf).Hash -ne 'B4D3FC8CFE3858541285E344ED8CAA6657950F7660CEF5CD172CDBBB9A1310D6') { throw 'Config differs from game' }
New-Item -ItemType Directory -Path $dest | Out-Null
Copy-Item -LiteralPath $dll -Destination "$dest\d3d9.dll"
Copy-Item -LiteralPath $conf -Destination "$dest\dgVoodoo.conf"
Get-FileHash -LiteralPath "$dest\d3d9.dll","$dest\dgVoodoo.conf"
