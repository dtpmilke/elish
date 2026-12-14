$ErrorActionPreference='Stop'
[Console]::OutputEncoding=[Text.Encoding]::UTF8
$ids=@('ACPI\ELSH3541\0','ACPI\QCOM251D\2&DABA3FF&0','ADSP\VEN_QCOM&DEV_2510&SUBSYS_MTP08250\3&2DD506EB&0&0','ADSP\VEN_QCOM&DEV_2510&SUBSYS_MTP08250\3&2DD506EB&0&1')
$nodes=@()
foreach($id in $ids){
 [Console]::Error.WriteLine('NODE '+$id)
 $props=@()
 $reg=Get-ItemProperty -LiteralPath ('HKLM:\SYSTEM\CurrentControlSet\Enum\'+$id) | Select-Object * -ExcludeProperty PS*
 $service=$null;$binary=$null;$sig=$null;$hash=$null;$inf=$null;$class=$null
 if($reg.Service){
  $service=Get-ItemProperty -LiteralPath ('HKLM:\SYSTEM\CurrentControlSet\Services\'+$reg.Service) | Select-Object * -ExcludeProperty PS*
  $binary=$service.ImagePath
  if($binary){
   $binary=$binary -replace '^\\SystemRoot',$env:SystemRoot -replace '^System32',($env:SystemRoot+'\System32') -replace '^\\\?\?\\',''
   if(Test-Path -LiteralPath $binary){$hash=Get-FileHash -LiteralPath $binary -Algorithm SHA256}
  }
 }
 if($reg.Driver){
  $class=Get-ItemProperty -LiteralPath ('HKLM:\SYSTEM\CurrentControlSet\Control\Class\'+$reg.Driver) | Select-Object * -ExcludeProperty PS*
  if($class.InfPath){$ip=Join-Path ($env:SystemRoot+'\INF') $class.InfPath; if(Test-Path $ip){$inf=Get-Content -LiteralPath $ip -Raw}}
 }
 $nodes += [pscustomobject]@{InstanceId=$id;Properties=$props;Enum=$reg;Class=$class;Service=$service;Binary=$binary;Signature=$sig;Hash=$hash;InstalledInf=$inf}
}
[pscustomobject]@{Timestamp=(Get-Date).ToString('o');Nodes=$nodes} | ConvertTo-Json -Depth 8 -Compress
