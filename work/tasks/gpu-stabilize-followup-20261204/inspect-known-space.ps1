$paths=@('C:\Users\user\dxg.etl','C:\Users\user\Documents\ChatGPT\elish','C:\Users\user\AppData\Local\Temp')
foreach($p in $paths){
  if(Test-Path -LiteralPath $p -PathType Leaf){ Get-Item -LiteralPath $p | Select-Object FullName,Length,LastWriteTime }
  elseif(Test-Path -LiteralPath $p){ $s=(Get-ChildItem -LiteralPath $p -Recurse -File -ErrorAction SilentlyContinue | Measure-Object Length -Sum).Sum; [pscustomobject]@{FullName=$p;Length=[int64]$s} }
}
