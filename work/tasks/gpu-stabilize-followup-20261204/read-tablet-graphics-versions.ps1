$ErrorActionPreference='Stop'
$os=Get-CimInstance Win32_OperatingSystem
'OS={0} Build={1} Version={2}' -f $os.Caption,$os.BuildNumber,$os.Version
foreach($p in @('C:\Windows\System32\d3d9on12.dll','C:\Windows\SysWOW64\d3d9on12.dll','C:\Windows\System32\qcdx12x86um8250.dll','C:\Windows\SysWOW64\qcdx12x86um8250.dll')){
  if(Test-Path -LiteralPath $p){$i=Get-Item -LiteralPath $p; $s=Get-AuthenticodeSignature -LiteralPath $p; '{0} Version={1} Size={2} Sig={3}' -f $p,$i.VersionInfo.FileVersion,$i.Length,$s.Status}
}
Get-CimInstance Win32_VideoController | Select-Object Name,DriverVersion,InfFilename,PNPDeviceID | Format-List
