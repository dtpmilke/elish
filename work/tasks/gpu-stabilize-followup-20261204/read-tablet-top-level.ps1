$ErrorActionPreference='Continue'
Get-ChildItem -LiteralPath 'C:\' -Force | Select-Object Mode,Length,Name,FullName | Format-Table -AutoSize
foreach($p in @('C:\Games','C:\elish','C:\Users\user\Downloads','C:\Users\user\AppData\Local\Temp')){
  if(Test-Path -LiteralPath $p){
    "-- $p --"
    Get-ChildItem -LiteralPath $p -Force | Sort-Object Length -Descending | Select-Object -First 25 Mode,Length,Name,FullName | Format-Table -AutoSize
  }
}
