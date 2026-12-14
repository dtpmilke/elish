$ErrorActionPreference = 'Continue'

Write-Output "=== C:\kd contents ==="
Get-ChildItem C:\kd -Force -ErrorAction SilentlyContinue | ForEach-Object {
  Write-Output ("  " + $_.Name + "  (" + $_.Length + " bytes)  " + $_.LastWriteTime.ToString('yyyy-MM-dd HH:mm:ss'))
}
if (-not (Test-Path C:\kd)) { Write-Output "  (C:\kd MISSING)" }

Write-Output "=== kd processes ==="
$procs = Get-Process -ErrorAction SilentlyContinue | Where-Object { $_.ProcessName -match 'kd|windbg|kdwrap|ntsd|cdb' }
if ($procs) {
  $procs | ForEach-Object { Write-Output ("  " + $_.ProcessName + "  PID=" + $_.Id) }
} else {
  Write-Output "  (none)"
}

Write-Output "=== in.txt (first 50 lines) ==="
if (Test-Path C:\kd\in.txt) {
  Get-Content C:\kd\in.txt -TotalCount 50
} else {
  Write-Output "  (no in.txt)"
}

Write-Output "=== out.log (tail 25) ==="
if (Test-Path C:\kd\out.log) {
  Get-Content C:\kd\out.log -Tail 25
} else {
  Write-Output "  (no out.log)"
}

Write-Output "=== DONE ==="
