$ErrorActionPreference='Continue'
$bases=@(
  'C:\Users\user\AppData\Local\Temp',
  'C:\Windows\Temp',
  'C:\Windows\SoftwareDistribution\Download',
  'C:\Windows\LiveKernelReports',
  'C:\Windows\Minidump',
  'C:\ProgramData\Microsoft\Windows\WER',
  'C:\Users\user\AppData\Local\CrashDumps',
  'C:\elish',
  'C:\Games'
)
foreach($base in $bases){
  if(Test-Path -LiteralPath $base){
    Write-Host "BASE=$base"
    Get-ChildItem -LiteralPath $base -Recurse -File -Force -ErrorAction SilentlyContinue |
      Sort-Object Length -Descending | Select-Object -First 12 |
      ForEach-Object { '{0,10:N1} MB  {1}  {2}' -f ($_.Length/1MB), $_.LastWriteTime.ToString('s'), $_.FullName }
  }
}
