param([switch]$Wrapped,[switch]$PresentOnly)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$root = 'C:\Games\GPU-validation-20261125'
$task = 'elish-d3d9on12-20261125'
$out = Join-Path $root $(if ($PresentOnly) { 'dgvoodoo-present' } elseif ($Wrapped) { 'dgvoodoo-control' } else { 'd3d9on12-r2' })
$done = Join-Path $out 'result.done'
if (Get-Process -Name FlatOut2 -ErrorAction SilentlyContinue) { throw 'Game is running' }
if ((Test-Path -LiteralPath $out) -or (Get-ScheduledTask -TaskName $task -ErrorAction SilentlyContinue)) {
    throw 'D3D9 job already exists; refusing to overwrite'
}
$argsLine = "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File $root\d3d9-run.ps1"
if ($Wrapped) { $argsLine += ' -Wrapped' }
if ($PresentOnly) { $argsLine += ' -PresentOnly' }
$act = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument $argsLine
$pr = New-ScheduledTaskPrincipal -UserId 'user' -LogonType Interactive -RunLevel Highest
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
Register-ScheduledTask -TaskName $task -Action $act -Principal $pr -Settings $settings | Out-Null
try {
    Start-ScheduledTask -TaskName $task
    $limit = (Get-Date).AddSeconds(120)
    do {
        if (Test-Path -LiteralPath $done) { Get-Content -LiteralPath $done; return }
        Start-Sleep -Milliseconds 350
    } while ((Get-Date) -lt $limit)
    throw 'Run timed out; collect artifacts before retry'
} finally { Unregister-ScheduledTask -TaskName $task -Confirm:$false }
