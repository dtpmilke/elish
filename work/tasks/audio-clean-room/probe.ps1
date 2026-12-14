$ErrorActionPreference='Stop'
[Console]::OutputEncoding=[Text.Encoding]::UTF8
$os=Get-CimInstance Win32_OperatingSystem
$cs=Get-CimInstance Win32_ComputerSystem
$pnp=@(Get-CimInstance Win32_PnPEntity | Select-Object Name,PNPDeviceID,PNPClass,Service,Status,ConfigManagerErrorCode,HardwareID,CompatibleID)
$drivers=@(Get-CimInstance Win32_PnPSignedDriver | Where-Object {$_.DeviceClass -match 'MEDIA|AudioEndpoint' -or $_.DeviceName -match 'audio|sound|codec|ADSP|DSP|I2S|SLIM|WCD|WSA'} | Select-Object DeviceName,DeviceID,DeviceClass,DriverVersion,DriverDate,InfName,DriverProviderName,IsSigned)
$services=@(Get-CimInstance Win32_Service | Where-Object {$_.Name -match 'Audio|MMCSS'} | Select-Object Name,State,StartMode,ExitCode)
$sys=@(Get-CimInstance Win32_SystemDriver | Where-Object {$_.Name -match 'audio|adsp|qcdsp|wcd|wsa|slim|i2s' -or $_.DisplayName -match 'audio|adsp|codec'} | Select-Object Name,DisplayName,State,StartMode,PathName,ExitCode)
$endpoints=@()
$base='HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\MMDevices\Audio'
foreach($direction in @('Render','Capture')) {
 if(Test-Path "$base\$direction") {foreach($key in Get-ChildItem "$base\$direction") {
  $v=Get-ItemProperty $key.PSPath
  $props=if(Test-Path ($key.PSPath+'\Properties')) {Get-ItemProperty ($key.PSPath+'\Properties')} else {$null}
  $endpoints += [pscustomobject]@{Direction=$direction;Id=$key.PSChildName;DeviceState=$v.DeviceState;Properties=$props}
 }}
}
[pscustomobject]@{Timestamp=(Get-Date).ToString('o');Identity=[Security.Principal.WindowsIdentity]::GetCurrent().Name;Computer=$cs.Name;Model=$cs.Model;OS=$os.Caption;Build=$os.BuildNumber;Architecture=$os.OSArchitecture;Boot=$os.LastBootUpTime;PnP=$pnp;SignedAudioDrivers=$drivers;Services=$services;SystemDrivers=$sys;Endpoints=$endpoints} | ConvertTo-Json -Depth 9 -Compress
