# kd-status.ps1: одним взглядом — жив ли harness, состояние канала, хвост лога.
param(
    [string]$KdDir = 'C:\kd',
    [int]$TailLines = 15
)
$ErrorActionPreference = 'SilentlyContinue'
$KdDir = [IO.Path]::GetFullPath($KdDir)

$kdWrap = Get-CimInstance Win32_Process -Filter "Name='powershell.exe'" | Where-Object { $_.CommandLine -match 'kdwrap\.ps1' }
$kdProc = Get-Process kd -ErrorAction SilentlyContinue

Write-Host "== wrapper =="
if ($kdWrap) { $kdWrap | ForEach-Object { Write-Host ("wrapper alive: pid={0} started={1}" -f $_.ProcessId, ([Management.ManagementDateTimeConverter]::ToDateTime($_.CreationDate)).ToString('s')) } }
else { Write-Host "wrapper: NOT RUNNING" -ForegroundColor Red }

Write-Host "`n== kd =="
if ($kdProc) { Write-Host ("kd alive: pid={0}" -f $kdProc.Id) } else { Write-Host "kd: not running" }

Write-Host "`n== status.json =="
$statusPath = Join-Path $KdDir 'status.json'
if (Test-Path -LiteralPath $statusPath) { Get-Content -LiteralPath $statusPath -Raw | ConvertFrom-Json | Format-List } else { Write-Host "no status.json" }

Write-Host "== out.log tail ($TailLines) =="
$logPath = Join-Path $KdDir 'out.log'
if (Test-Path -LiteralPath $logPath) { Get-Content -LiteralPath $logPath -Tail $TailLines } else { Write-Host "no out.log" }
