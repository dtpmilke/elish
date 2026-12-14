$ErrorActionPreference = 'Stop'
$root = 'HKLM:\SYSTEM\CurrentControlSet\Services\QCDX'
$driver = Get-CimInstance Win32_SystemDriver -Filter "Name='QCDX'"
$path = 'C:\Windows\System32\DriverStore\FileRepository\qcdx8250.inf_arm64_a5505ccbf9897acf\qcdxkm8250.sys'
"QCDX_STATE=$($driver.State) START=$((Get-ItemProperty $root).Start)"
"SHA1=$((Get-FileHash $path -Algorithm SHA1).Hash) SIGNATURE=$((Get-AuthenticodeSignature $path).Status)"
"OVERRIDE=$(Test-Path "$root\StartOverride") ARMED=$(Test-Path 'C:\elish\gpu\armed')"
$battery = Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Services\elishbat'
"BATTERY_GUARD=$($battery.Guard)"
$cv = Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion'
"BUILD=$($cv.CurrentBuild).$($cv.UBR) BOOT=$((Get-CimInstance Win32_OperatingSystem).LastBootUpTime.ToString('o'))"
if ($driver.State -ne 'Stopped' -or (Get-ItemProperty $root).Start -ne 4 -or
    (Test-Path "$root\StartOverride") -or (Test-Path 'C:\elish\gpu\armed')) { throw 'Not quiescent' }
if ((Get-FileHash $path -Algorithm SHA1).Hash -ne '1E2BEA090AA2BFAA3925CDAAE9D50B048A19B931' -or (Get-AuthenticodeSignature $path).Status -ne 'Valid') { throw 'Wrong baseline driver' }
'SERVICE_GATE_OK_P1X'
