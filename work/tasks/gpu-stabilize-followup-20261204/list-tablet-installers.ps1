$ErrorActionPreference='Continue'
foreach($p in @('C:\Games\Need for Speed - Underground (USA) (En,Fr,De,Es,It,Nl,Sv,Zh,Ko)','C:\Games\dgVoodoo2','C:\elishpkg')){
  if(Test-Path -LiteralPath $p){"-- $p --";Get-ChildItem -LiteralPath $p -Force | Select-Object Name,Length,FullName | Format-Table -AutoSize}
}
