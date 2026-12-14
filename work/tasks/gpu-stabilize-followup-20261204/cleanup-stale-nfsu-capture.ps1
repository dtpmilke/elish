$ErrorActionPreference='Stop'
$p='C:\Games\elish-nfsu-gpu-20261204-wpr'
$etl='C:\Games\elish-nfsu-gpu-20261204.etl'
if((Get-Command wpr.exe).Source -and (& wpr.exe -status | Out-String) -notmatch '(?im)^\s*WPR is not recording\s*$'){throw 'WPR is active'}
if(Test-Path -LiteralPath $p){
  $items=@(Get-ChildItem -LiteralPath $p -Force)
  if($items.Count -gt 0){throw 'Refusing non-empty capture directory'}
  Remove-Item -LiteralPath $p -Force
}
if(Test-Path -LiteralPath $etl){
  if((Get-FileHash -Algorithm SHA256 -LiteralPath $etl).Hash -ne '322F3F2F65F9A3B8A4C66DFC1B4595B4E944678E82E54C16F727F3FC9F7D7ED0'){throw 'Unexpected ETL hash'}
  Remove-Item -LiteralPath $etl -Force
}
'STALE_CAPTURE_CLEANED'
