$ErrorActionPreference='Continue'
$paths=@('C:\Data','C:\elish','C:\elishpkg','C:\qcw','C:\Program Files','C:\Program Files (x86)','C:\inetpub','C:\Temp','C:\$Recycle.Bin')
$paths += @(Get-ChildItem 'C:\' -Force -Directory -Filter 'found.*' -ErrorAction SilentlyContinue | Select-Object -ExpandProperty FullName)
foreach($p in $paths){
  if(Test-Path -LiteralPath $p){
    $sum=(Get-ChildItem -LiteralPath $p -Recurse -File -Force -ErrorAction SilentlyContinue | Measure-Object Length -Sum).Sum
    '{0,12:N0} MB  {1}' -f ([double]$sum/1MB), $p
  }
}
