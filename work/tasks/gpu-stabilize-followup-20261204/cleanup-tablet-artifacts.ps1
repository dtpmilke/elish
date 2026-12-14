$ErrorActionPreference='Stop'
if ((wpr.exe -status | Out-String) -notmatch '(?im)^\s*WPR is not recording\s*$') { throw 'WPR is active; refusing cleanup' }
if (Get-Process -Name 'context-control-x86' -ErrorAction SilentlyContinue) { throw 'context-control is running; refusing cleanup' }
$targets=@(
  'C:\Games\FlatOut 2',
  'C:\Games\FO2-warp-20261125',
  'C:\Games\GPU-validation-20261125',
  'C:\Games\NFSU-install-20261125',
  'C:\Games\dxredist',
  'C:\Games\oalinst',
  'C:\Games\directx_Jun2010_redist.exe',
  'C:\Games\AssaultCube_setup.exe',
  'C:\Games\dgVoodoo2.zip',
  'C:\Games\oalinst.zip',
  'C:\Windows\LiveKernelReports\WATCHDOG-20261203-1545.dmp',
  'C:\Users\user\AppData\Local\Temp\elish-adreno-check-20261203',
  'C:\Users\user\AppData\Local\Temp\elish-kd-symbols'
)
$items=@()
foreach($p in $targets){ if(Test-Path -LiteralPath $p){ $items += Get-Item -LiteralPath $p -Force } }
$items += @(Get-ChildItem 'C:\Games' -Recurse -File -Filter '*.etl' -Force -ErrorAction SilentlyContinue |
  Where-Object { $_.FullName -match '\\(elish-|FO2-warp-|GPU-validation-)' })
$items += @(Get-ChildItem 'C:\Windows\Temp' -File -Filter '*.evtx' -Force -ErrorAction SilentlyContinue)
$items += @(Get-ChildItem 'C:\Users\user\AppData\Local\CrashDumps' -File -Filter 'Speed.exe.*.dmp' -Force -ErrorAction SilentlyContinue)
$items = @($items | Sort-Object FullName -Unique)
$bytes=0; $count=0
foreach($item in $items){
  if($item.PSIsContainer){ $n=(Get-ChildItem -LiteralPath $item.FullName -Recurse -File -Force -ErrorAction SilentlyContinue | Measure-Object Length -Sum).Sum }
  else { $n=$item.Length }
  $bytes += [int64]$n; $count++
}
Write-Host ("DELETE_COUNT={0} DELETE_BYTES={1}" -f $count,$bytes)
foreach($item in $items){ Remove-Item -LiteralPath $item.FullName -Recurse -Force -ErrorAction Stop }
Get-PSDrive C | Select-Object Name,Free
