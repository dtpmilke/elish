param([ValidateSet('arm64','x86')][string]$Arch,[switch]$Visible)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$root = 'C:\Games\GPU-validation-20261125'
$tag = if ($Visible) { "$Arch-visible" } else { $Arch }
$task = "elish-gpu-validation-20261125-$tag"
$done = "$root\$tag\result.done"
if (Test-Path -LiteralPath "$root\$tag") { throw 'Benchmark directory already exists; refusing to overwrite' }
if (Get-Process -Name FlatOut2 -ErrorAction SilentlyContinue) { throw 'Close FlatOut2 before the benchmark' }
if (Get-ScheduledTask -TaskName $task -ErrorAction SilentlyContinue) { throw 'Task name already exists' }
$pr = New-ScheduledTaskPrincipal -UserId 'user' -LogonType Interactive -RunLevel Highest
$arg = "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File $root\bench.ps1 -Arch $Arch"
if ($Visible) { $arg += ' -Visible' }
$act = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument $arg
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
Register-ScheduledTask -TaskName $task -Action $act -Principal $pr -Settings $settings | Out-Null
try {
    Start-ScheduledTask -TaskName $task
    $limit = (Get-Date).AddSeconds(145)
    do {
        if (Test-Path -LiteralPath $done) { Get-Content -LiteralPath $done; break }
        Start-Sleep -Milliseconds 300
    } while ((Get-Date) -lt $limit)
    if (-not (Test-Path -LiteralPath $done)) { throw 'Benchmark timeout; do not repeat blindly' }
} finally {
    Unregister-ScheduledTask -TaskName $task -Confirm:$false
}
