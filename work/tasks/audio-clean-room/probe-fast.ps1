$ErrorActionPreference='Stop'
[Console]::OutputEncoding=[Text.Encoding]::UTF8
$cv=Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion'
$pnp=@(Get-PnpDevice -PresentOnly | Select-Object Status,Class,FriendlyName,InstanceId,Problem)
$svc=@(Get-Service Audiosrv,AudioEndpointBuilder,MMCSS | Select-Object Name,Status,StartType)
$eps=@()
foreach($d in @('Render','Capture')) {
 $path='HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\MMDevices\Audio\'+$d
 if(Test-Path $path) {foreach($k in Get-ChildItem $path) {
  $v=Get-ItemProperty $k.PSPath
  $eps += [pscustomobject]@{Direction=$d;Id=$k.PSChildName;DeviceState=$v.DeviceState}
 }}
}
[pscustomobject]@{Timestamp=(Get-Date).ToString('o');Computer=$env:COMPUTERNAME;Identity=[Security.Principal.WindowsIdentity]::GetCurrent().Name;Build=$cv.CurrentBuild;UBR=$cv.UBR;PnP=$pnp;Services=$svc;Endpoints=$eps} | ConvertTo-Json -Depth 5 -Compress
