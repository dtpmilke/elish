$p='C:\Users\user\AppData\Local\Temp\wct866D.tmp'
if(Test-Path -LiteralPath $p -PathType Leaf){
  $i=Get-Item -LiteralPath $p
  if($i.Length -ne 145027984 -or $i.LastWriteTime -ge [datetime]'2026-12-04T00:00:00'){ throw 'Refusing unexpected temp file' }
  Remove-Item -LiteralPath $p -Force
  Write-Host 'REMOVED_OLD_TEMP=145027984'
}
Get-PSDrive C | Select-Object Name,Free
