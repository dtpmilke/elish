$ErrorActionPreference='Continue'
Get-Service wuauserv,usosvc,bits,DoSvc -ErrorAction SilentlyContinue | Select-Object Name,Status,StartType | Format-Table -AutoSize
foreach($p in @('HKLM:\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate','HKLM:\SOFTWARE\Policies\Microsoft\Windows\WindowsUpdate\AU','HKLM:\SYSTEM\CurrentControlSet\Services\wuauserv','HKLM:\SYSTEM\CurrentControlSet\Services\UsoSvc')){
  if(Test-Path -LiteralPath $p){"-- $p --";Get-ItemProperty -LiteralPath $p | Select-Object * -ExcludeProperty PSPath,PSParentPath,PSChildName,PSDrive,PSProvider | Format-List}
}
