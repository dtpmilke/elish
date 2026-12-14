$ErrorActionPreference='Stop'
if ($env:COMPUTERNAME -ne 'REDACTED') { throw 'Unexpected host' }
$base='C:\Games\elish-nfsu-gpu-20261204'
if (Test-Path -LiteralPath "$base.ready" -PathType Leaf) {
    [IO.File]::WriteAllText("$base.stop",[DateTimeOffset]::Now.ToString('o'))
    "OWN_TRACE_STOP_REQUESTED"
} elseif (Test-Path -LiteralPath "$base.etl" -PathType Leaf) { 'TRACE_ALREADY_SAVED' }
else { 'NO_OWN_ACTIVE_TRACE' }
$tag='elish-nfsu-live-29e8fe01f22a43d29a73bbf95479af05'
if (!(Get-Process -Name Speed -ErrorAction SilentlyContinue) -and (Get-ScheduledTask -TaskName $tag -ErrorAction SilentlyContinue)) {
    Unregister-ScheduledTask -TaskName $tag -Confirm:$false
    'EXITED_LAUNCH_TASK_REMOVED'
}
