param([switch]$SelfTest)
$ErrorActionPreference='Stop'
function HexStatus($Value) {
  if ($null -eq $Value -or "$Value" -eq '') { return $null }
  return ('0x{0:X8}' -f [uint32]([long]$Value -band 4294967295L))
}
function Classify($Code, $Media, $NdisCount, $Ipv4, $DevNodeStatus) {
  $pnp=if($null -eq $Code){'Unknown'}elseif($Code -ne 0){'Failed'}elseif($null -eq $DevNodeStatus){'NoProblemReported'}elseif(([long]$DevNodeStatus -band 8) -ne 0){'Started'}else{'NotStarted'}
  $visible=if($null -eq $NdisCount){'Unknown'}elseif($NdisCount -eq 1){'Present'}elseif($NdisCount -eq 0){'Absent'}else{'Ambiguous'}
  $assoc=if($NdisCount -eq 1 -and ([string]$Media -in @('1','Connected'))){'MediaConnected'}elseif($NdisCount -eq 1 -and ([string]$Media -in @('2','Disconnected'))){'MediaDisconnected'}else{'Unknown'}
  return [ordered]@{ Pnp=$pnp; Interface=$visible; Association=$assoc; IPv4=$Ipv4; SSH='UnverifiedFromExternalClient' }
}
function Has-PreferredIPv4($Rows) {
  foreach($row in $Rows) {
    if([string]$row.AddressState -ne 'Preferred'){continue}
    $ip=$null
    if([Net.IPAddress]::TryParse([string]$row.IPAddress,[ref]$ip) -and "$($ip.AddressFamily)" -eq 'InterNetwork'){
      $b=$ip.GetAddressBytes()
      if($b[0] -ne 0 -and $b[0] -ne 127 -and $b[0] -lt 224 -and -not ($b[0] -eq 169 -and $b[1] -eq 254)){return $true}
    }
  }
  return $false
}
if($SelfTest) {
  function Assert($Truth,$Label){if(-not $Truth){throw "FAIL $Label"}; "PASS $Label"}
  $no=Classify 10 $null 0 'Unknown'
  Assert ($no.Pnp -eq 'Failed' -and $no.Interface -eq 'Absent' -and $no.Association -eq 'Unknown') 'Code 10 does not imply an NDIS interface'
  $disc=Classify 0 2 1 'Absent' 8
  Assert ($disc.Pnp -eq 'Started' -and $disc.Interface -eq 'Present' -and $disc.Association -eq 'MediaDisconnected') 'started is not associated'
  $yes=Classify 0 'Connected' 1 'Present' 8
  Assert ($yes.Association -eq 'MediaConnected' -and $yes.IPv4 -eq 'Present' -and $yes.SSH -eq 'UnverifiedFromExternalClient') 'connected does not imply SSH'
  Assert ((Classify 0 1 2 'Unknown').Association -eq 'Unknown') 'ambiguous interfaces fail closed'
  Assert ((HexStatus -1073741823) -eq '0xC0000001' -and (HexStatus ([uint32]3221225473)) -eq '0xC0000001' -and (HexStatus $null) -eq $null) 'signed and unsigned NTSTATUS'
  Assert ((Classify 0 0 0 'Unknown' 0).Pnp -eq 'NotStarted' -and (Classify 0 0 0 'Unknown' $null).Pnp -eq 'NoProblemReported') 'Code 0 alone does not imply DN_STARTED'
  $autoconf=[pscustomobject]@{IPAddress='169.254.2.3';AddressState='Preferred'}
  $tentative=[pscustomobject]@{IPAddress='192.0.2.10';AddressState='Tentative'}
  $preferred=[pscustomobject]@{IPAddress='192.0.2.10';AddressState='Preferred'}
  Assert ((-not (Has-PreferredIPv4 @($autoconf,$tentative))) -and (Has-PreferredIPv4 @($preferred))) 'APIPA and tentative IPv4 are not present'
  return
}

$arch=$env:PROCESSOR_ARCHITECTURE
if($arch -ne 'ARM64'){throw 'Tablet-only. Use -SelfTest on the host PC.'}
$os=Get-CimInstance Win32_OperatingSystem -Property LastBootUpTime,BuildNumber
$model=Get-CimInstance Win32_ComputerSystem -Property Model
$pnpReadError=$false
try {
  $inventory=@(Get-CimInstance Win32_PnPEntity -Property PNPDeviceID,Status -Filter "Present = TRUE AND (PNPDeviceID LIKE 'PCI%VEN_17CB&DEV_1101&SUBSYS_010817CB&REV_01%' OR PNPDeviceID LIKE 'ACPI%VEN_QCOM&DEV_253A&SUBSYS_MTP08250%')")
} catch { $inventory=@(); $pnpReadError=$true }
$identity=@($inventory | Where-Object PNPDeviceID -Match '^ACPI\\VEN_QCOM&DEV_253A&SUBSYS_MTP08250(?:&[^\\]+)?\\')
if($model.Model -notmatch '(?i)Xiaomi Pad 5 Pro|^elish$|^M2105K81AC$' -and $identity.Count -ne 1){
  throw 'Could not verify the elish tablet identity. No further probes were run.'
}
$found=@($inventory | Where-Object PNPDeviceID -Match '^PCI\\VEN_17CB&DEV_1101&SUBSYS_010817CB&REV_01\\')
$boot=$os.LastBootUpTime.ToUniversalTime().ToString('o')
$result=[ordered]@{
  BootUTC=$boot; SampleUTC=[DateTime]::UtcNow.ToString('o'); Build=$os.BuildNumber
  Architecture=$arch; Computer=$env:COMPUTERNAME
  SessionId=(Get-Process -Id $PID).SessionId
  PnpMatches=$found.Count; InstanceId=$null; DriverInf=$null
  ProblemCode=$null; ProblemStatusHex=$null; DevNodeStatusHex=$null; PnpStatus=$null
  ReadErrors=@(); Stages=(Classify $null $null $null 'Unknown')
}
if($pnpReadError){$result.PnpMatches=$null; $result.ReadErrors+='PnpInventoryUnavailable'}
if($found.Count -eq 1){
  $id=$found[0].PNPDeviceID
  $result.InstanceId=$id
  $result.PnpStatus=[string]$found[0].Status
  try {$result.ProblemCode=(Get-PnpDeviceProperty -InstanceId $id -KeyName 'DEVPKEY_Device_ProblemCode').Data}
  catch {$result.ReadErrors+= 'ProblemCodeUnavailable'}
  try {$result.ProblemStatusHex=HexStatus (Get-PnpDeviceProperty -InstanceId $id -KeyName 'DEVPKEY_Device_ProblemStatus').Data}
  catch {$result.ReadErrors+= 'ProblemStatusUnavailable'}
  try {$result.DriverInf=[string](Get-PnpDeviceProperty -InstanceId $id -KeyName 'DEVPKEY_Device_DriverInfPath').Data}
  catch {$result.ReadErrors+= 'InfUnavailable'}
  $dn=$null
  try { $dn=(Get-PnpDeviceProperty -InstanceId $id -KeyName 'DEVPKEY_Device_DevNodeStatus').Data; $result.DevNodeStatusHex=HexStatus $dn }
  catch {$result.ReadErrors+='DevNodeStatusUnavailable'}
  $count=$null;$media=$null;$ipv4='Unknown'
  try {
    $adapters=@(Get-NetAdapter -Physical -IncludeHidden | Where-Object {$_.PnPDeviceID -eq $id -and $_.Status -ne 'Not Present'})
    $count=$adapters.Count
    if($count -eq 1) {
      $media=$adapters[0].MediaConnectState
      try {
        $ip4=@(Get-NetIPAddress -InterfaceIndex $adapters[0].InterfaceIndex -AddressFamily IPv4 -ErrorAction Stop)
        $ipv4=if(Has-PreferredIPv4 $ip4){'Present'}else{'Absent'}
      } catch {
        if($_.CategoryInfo.Category -eq 'ObjectNotFound'){$ipv4='Absent'}else{$result.ReadErrors+='IPv4Unavailable'}
      }
    }
  } catch {$result.ReadErrors+='NetAdapterUnavailable'}
  $result.Stages=Classify $result.ProblemCode $media $count $ipv4 $dn
}
$result | ConvertTo-Json -Depth 4

