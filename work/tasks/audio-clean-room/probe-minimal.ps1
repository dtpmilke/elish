$ErrorActionPreference='Stop'
[Console]::OutputEncoding=[Text.Encoding]::UTF8
$nodes=@()
foreach($id in @('ACPI\ELSH3541\0','ACPI\QCOM251D\2&DABA3FF&0')){
 $r=Get-ItemProperty -LiteralPath ('HKLM:\SYSTEM\CurrentControlSet\Enum\'+$id)
 $c=Get-ItemProperty -LiteralPath ('HKLM:\SYSTEM\CurrentControlSet\Control\Class\'+$r.Driver)
 $s=Get-ItemProperty -LiteralPath ('HKLM:\SYSTEM\CurrentControlSet\Services\'+$r.Service)
 $inf=Get-Content -LiteralPath ($env:SystemRoot+'\INF\'+$c.InfPath) -Raw
 $nodes += [pscustomobject]@{InstanceId=$id;Service=[string]$r.Service;Driver=[string]$r.Driver;ConfigFlags=$r.ConfigFlags;HardwareID=@($r.HardwareID);InfPath=[string]$c.InfPath;Provider=[string]$c.ProviderName;Version=[string]$c.DriverVersion;ImagePath=[string]$s.ImagePath;Start=$s.Start;InstalledInf=[string]$inf}
}
[pscustomobject]@{Timestamp=(Get-Date).ToString('o');Nodes=$nodes} | ConvertTo-Json -Depth 4 -Compress
