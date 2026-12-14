$ErrorActionPreference='Continue'
foreach($base in @('C:\Games','C:\Windows\LiveKernelReports','C:\Users\user\AppData\Local\CrashDumps','C:\Windows\Temp')){
  if(Test-Path -LiteralPath $base){
    $files=Get-ChildItem -LiteralPath $base -Recurse -File -Force -ErrorAction SilentlyContinue |
      Where-Object { $_.Extension -in '.etl','.dmp','.evtx' }
    $sum=($files | Measure-Object Length -Sum).Sum
    "BASE=$base TOTAL_MB=$([math]::Round($sum/1MB,1)) COUNT=$($files.Count)"
    $files | Sort-Object Length -Descending | ForEach-Object {
      '{0,10:N1} MB  {1}  {2}' -f ($_.Length/1MB), $_.LastWriteTime.ToString('s'), $_.FullName
    }
  }
}
