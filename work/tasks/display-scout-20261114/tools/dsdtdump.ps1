# dsdtdump.ps1 - только чтение: сохраняет DSDT текущей загрузки из HKLM:\HARDWARE\ACPI\DSDT в C:\elish\gpu\dsdt-live.aml
# Запуск на планшете: powershell -NoProfile -ExecutionPolicy Bypass -File C:\elish\gpu\dsdtdump.ps1
$ErrorActionPreference = 'Stop'
$root = 'HKLM:\HARDWARE\ACPI\DSDT'
$oem = Get-ChildItem $root | Select-Object -First 1
$tbl = Get-ChildItem $oem.PSPath | Select-Object -First 1
$rev = Get-ChildItem $tbl.PSPath | Select-Object -First 1
$bytes = (Get-ItemProperty $rev.PSPath).'00000000'
$out = 'C:\elish\gpu\dsdt-live.aml'
[System.IO.File]::WriteAllBytes($out, $bytes)
$sha = (Get-FileHash $out -Algorithm SHA1).Hash
"path=$($rev.Name) len=$($bytes.Length) sha1=$sha"
