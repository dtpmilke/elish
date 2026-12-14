$ErrorActionPreference = 'Stop'
$kd = 'C:\kd'
$ts = Get-Date -Format 'yyyyMMdd-HHmmss'

Write-Output "=== fresh-kd $ts ==="

$procs = Get-CimInstance Win32_Process
$killed = @()
foreach ($p in $procs) {
  if ($p.Name -eq 'kd.exe' -or ($p.Name -eq 'powershell.exe' -and $p.CommandLine -match '[\\/]tools[\\/]kd(-v3)?[\\/]kdwrap.ps1')) {
    try { Stop-Process -Id $p.ProcessId -Force -ErrorAction Stop; $killed += "$($p.Name):$($p.ProcessId)" } catch {}
  }
}
Write-Output ("killed: " + ($killed -join ', '))
Start-Sleep -Seconds 2

foreach ($name in @('out.log','in.txt','break','status.json')) {
  $src = Join-Path $kd $name
  if (Test-Path $src) {
    $dst = Join-Path $kd ($name + '.' + $ts)
    if (Test-Path $dst) { throw "Refuse overwrite $dst" }
    Move-Item $src $dst -Force
    Write-Output ("archived: " + $name + " -> " + $name + "." + $ts)
  }
}

$appx = Get-AppxPackage -Name '*WinDbg*' -ErrorAction SilentlyContinue | Select-Object -First 1
if (-not $appx) { throw 'WinDbg appx not found; cannot resolve kd.exe' }
$kdExe = Join-Path $appx.InstallLocation 'amd64\kd.exe'
if (-not (Test-Path $kdExe)) { throw "kd.exe missing at $kdExe" }

$p = Start-Process powershell.exe -ArgumentList @('-NoProfile','-ExecutionPolicy','Bypass','-File','C:\elish-pc\tools\kd-v3\kdwrap.ps1','-KdExe',"`"$kdExe`"") -WindowStyle Hidden -PassThru
Write-Output ("kdwrap started wrapper=" + $p.Id)

$deadline = (Get-Date).AddSeconds(30)
do {
  Start-Sleep -Seconds 1
  $text = if (Test-Path (Join-Path $kd 'out.log')) { Get-Content (Join-Path $kd 'out.log') -Raw } else { '' }
  if ($text -match 'Waiting to reconnect|no_debuggee') { Write-Output ('KD_FRESH_READY wrapper=' + $p.Id); exit 0 }
} while ((Get-Date) -lt $deadline)

Write-Output "TIMEOUT waiting for fresh kd; last out.log:"
Get-Content (Join-Path $kd 'out.log') -Tail 10 -ErrorAction SilentlyContinue
throw 'Fresh kd not ready'
