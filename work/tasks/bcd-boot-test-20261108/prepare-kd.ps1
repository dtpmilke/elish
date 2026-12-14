param([switch]$AndroidVerified)
$ErrorActionPreference='Stop'
if (-not $AndroidVerified) { throw 'Android identity must be verified immediately before this script' }
$dest=$PSScriptRoot
$old=Get-Content 'C:\kd\out.log' -Raw -ErrorAction SilentlyContinue
if ($old -match 'Kernel Debugger connection established|System Uptime') { throw 'Existing session may be live; do not stop kd' }
$processes=Get-CimInstance Win32_Process
foreach ($p in $processes) {
 if ($p.Name -eq 'kd.exe' -or ($p.Name -eq 'powershell.exe' -and $p.CommandLine -match '[\\/]tools[\\/]kd[\\/]kdwrap.ps1')) {
  Stop-Process -Id $p.ProcessId -Force
 }
}
Start-Sleep -Seconds 2
foreach ($name in @('out.log','in.txt','break')) {
 $source=Join-Path 'C:\kd' $name
 if (Test-Path $source) {
  $backup=Join-Path $dest ('preboot-'+$name)
  if (Test-Path $backup) { throw ('Refuse overwrite '+$backup) }
  Move-Item $source $backup
 }
}
$p=Start-Process powershell.exe -ArgumentList @('-NoProfile','-ExecutionPolicy','Bypass','-File','C:\elish-pc\tools\kd\kdwrap.ps1') -WindowStyle Hidden -PassThru
$deadline=(Get-Date).AddSeconds(25)
do {
 Start-Sleep -Seconds 1
 $text=if(Test-Path 'C:\kd\out.log') { Get-Content 'C:\kd\out.log' -Raw } else { '' }
 if ($text -match 'Waiting to reconnect|no_debuggee') { Write-Output ('KD_FRESH_READY wrapper='+$p.Id); exit 0 }
} while ((Get-Date) -lt $deadline)
throw 'Fresh kd not ready; no boot'
