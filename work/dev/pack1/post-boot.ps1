$ErrorActionPreference = 'Continue'
'boot: ' + (Get-CimInstance Win32_OperatingSystem).LastBootUpTime
'--- sha1:'
foreach ($f in 'elishbat','elishtsens','nvtbb','elishpcie','elishsleepst') { $p="C:\Windows\System32\drivers\$f.sys"; if (Test-Path $p) { "{0} {1}" -f $f, (Get-FileHash $p -Algorithm SHA1).Hash.Substring(0,8) } }
'--- services:'
Get-Service elishbat,elishtsens,elishwav,nvtbb,elishpcie,elishsleepst,elishbl,qcpep -ErrorAction SilentlyContinue | Format-Table Name,Status -AutoSize | Out-String
'--- problem devices:'
Get-PnpDevice -PresentOnly | Where-Object { $_.Status -ne 'OK' } | Select-Object Status,Class,FriendlyName,InstanceId | Format-Table -AutoSize | Out-String -Width 200
'--- elishsleepst:'
Get-ItemProperty HKLM:\SYSTEM\CurrentControlSet\Services\elishsleepst | Select-Object Guard,OneShot,Sleep_Err,Sleep_Valid,Sleep_RpmOff,Sleep_aosd_Count,Sleep_cxsd_Count,Sleep_ddr_Count | Format-List | Out-String
'--- elishbat:'
$b = Get-ItemProperty HKLM:\SYSTEM\CurrentControlSet\Services\elishbat; "ChgCtl=$($b.ChgCtl) Guard=$($b.Guard) ChgCtlErr=$($b.ChgCtlErr) ChgCtlState=$($b.ChgCtlState) ChgReadErr=$($b.ChgReadErr)"
Get-WmiObject Win32_Battery | Select-Object EstimatedChargeRemaining,BatteryStatus,DesignVoltage | Format-List | Out-String
'--- tsens:'
Get-ItemProperty HKLM:\SYSTEM\CurrentControlSet\Services\elishtsens -ErrorAction SilentlyContinue | Select-Object ThermCtl,OneShot,Guard | Format-List | Out-String
Get-ItemProperty HKLM:\SYSTEM\CurrentControlSet\Services\elishtsens\Readings -ErrorAction SilentlyContinue | Format-List | Out-String
'--- audio:'
Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Enum\ACPI\ELSH3541\0\Device Parameters' | Select-Object DspLife,DspMask,DspEnable | Format-List | Out-String
'--- wifi:'
Get-NetAdapter | Select-Object Name,Status | Format-Table -AutoSize | Out-String
if (Test-Path C:\Windows\elish-wifi.log) { Get-Content C:\Windows\elish-wifi.log -Tail 5 }
