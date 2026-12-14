$ErrorActionPreference = 'Stop'
$driver = Get-CimInstance Win32_SystemDriver -Filter "Name='QCDX'"
$path = 'C:\Windows\System32\DriverStore\FileRepository\qcdx8250.inf_arm64_a5505ccbf9897acf\qcdxkm8250.sys'
$hash = (Get-FileHash -LiteralPath $path -Algorithm SHA1).Hash
if ($hash -ne '61797B942C3531C1FDF5C52AB63B87F846BC2CEE') { throw "Unexpected driver $hash" }
"DRIVER=$hash STATE=$($driver.State)"
Get-PnpDevice -Class Display | ForEach-Object { "DISPLAY=$($_.InstanceId) STATUS=$($_.Status)" }
$cancel = 'C:\elish\pkg\fwt3-autostart-prep.ps1'
if (-not (Test-Path -LiteralPath $cancel)) { throw 'Cancel script absent' }
& powershell.exe -NoProfile -ExecutionPolicy Bypass -File $cancel -Cancel
if ($LASTEXITCODE -ne 0) { throw 'Cancel failed' }
if ((Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Services\QCDX').Start -ne 4) { throw 'Start not 4' }
'RECOVERY_GATE_OK'
