& {
$ErrorActionPreference='Stop'
$name='ElishHalProbe1312'
$sys="C:\Windows\System32\drivers\$name.sys"
$etl="C:\Windows\System32\LogFiles\$name.etl"
$key="HKLM:\SYSTEM\CurrentControlSet\Services\$name"
if((Get-CimInstance Win32_OperatingSystem).LastBootUpTime.ToString('yyyyMMddHHmmss') -ne '20261213202220'){throw 'Different boot'}
if((Get-FileHash -LiteralPath $etl).Hash -ne 'EXPECTED_HASH'){throw 'ETL mismatch'}
Remove-Item -LiteralPath $etl
"REMAINS=$([int](Test-Path $sys)),$([int](Test-Path $key)),$([int](Test-Path $etl))"
"DISPLAY=$((Get-Service BasicDisplay).Status)"
}
