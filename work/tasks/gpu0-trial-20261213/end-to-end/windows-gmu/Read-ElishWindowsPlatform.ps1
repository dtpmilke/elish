param([switch]$FirmwareOnly)
$ErrorActionPreference='Stop'
$name=(Get-ItemPropertyValue 'HKLM:\SYSTEM\CurrentControlSet\Control\ComputerName\ActiveComputerName' ComputerName)
$arch=[Runtime.InteropServices.RuntimeInformation]::OSArchitecture
if(!$FirmwareOnly -and ($name -ne 'EL' -or "$arch" -ne 'Arm64')) { throw 'Expected the EL ARM64 tablet' }
if(-not ('Elish.Acpi' -as [type])){
Add-Type -TypeDefinition @"
using System.Runtime.InteropServices;
namespace Elish {
 public static class Acpi {
  [DllImport("kernel32.dll", SetLastError=true)]
  public static extern uint EnumSystemFirmwareTables(uint provider, byte[] buffer, uint size);
  [DllImport("kernel32.dll", SetLastError=true)]
  public static extern uint GetSystemFirmwareTable(uint provider, uint id, byte[] buffer, uint size);
 }
}
"@
}
function Read-TableList {
 $provider=[uint32]0x41435049
 $n=[Elish.Acpi]::EnumSystemFirmwareTables($provider,$null,0)
 if($n -lt 4 -or $n -gt 4096 -or $n%4){throw "Firmware table list length: $n"}
 $bytes=[byte[]]::new($n)
 if([Elish.Acpi]::EnumSystemFirmwareTables($provider,$bytes,$n) -ne $n){throw 'Firmware table list changed'}
 for($i=0;$i -lt $n;$i+=4){[Text.Encoding]::ASCII.GetString($bytes,$i,4)}
}
$tables=@(Read-TableList)
[pscustomobject]@{Machine=$name;Architecture=[string]$arch;AcpiTables=$tables;IortListed=('IORT' -cin $tables)} | ConvertTo-Json -Depth 3
if('IORT' -cin $tables){
 $provider=[uint32]0x41435049; $id=[BitConverter]::ToUInt32([Text.Encoding]::ASCII.GetBytes('IORT'),0)
 $n=[Elish.Acpi]::GetSystemFirmwareTable($provider,$id,$null,0)
 if($n -lt 48 -or $n -gt 262144){throw "IORT length: $n"}
 $raw=[byte[]]::new($n)
 if([Elish.Acpi]::GetSystemFirmwareTable($provider,$id,$raw,$n) -ne $n){throw 'IORT changed'}
 $sum=0; foreach($v in $raw){$sum=($sum+$v)-band 255}
 if([Text.Encoding]::ASCII.GetString($raw,0,4) -cne 'IORT' -or [BitConverter]::ToUInt32($raw,4)-ne $n -or $sum){throw 'Invalid IORT header'}
 [pscustomobject]@{IortRevision=$raw[8];IortBytes=$n;IortBase64=[Convert]::ToBase64String($raw)} | ConvertTo-Json -Compress
}
if(!$FirmwareOnly){
 foreach($c in 'Display','USB','USBDevice','HIDClass','Media','AudioEndpoint','Bluetooth','Net'){
   "PnP class: $c"
   & pnputil.exe /enum-devices /connected /class $c
 }
}
