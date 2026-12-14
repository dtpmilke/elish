$ErrorActionPreference = 'Stop'
if ($env:COMPUTERNAME -ne 'REDACTED') { throw 'Unexpected Windows host' }
$task = Get-ScheduledTask -TaskName 'elish-NFSU-install-20261125'
$info = $task | Get-ScheduledTaskInfo
"SETUP_TASK=$($task.State) LAST_RESULT=$($info.LastTaskResult)"
Get-Process -ErrorAction SilentlyContinue | Where-Object { $_.ProcessName -match '^(setup|autorun|ikernel|idriver|speed|_ins.*)$' -and $_.SessionId -ne 0 } |
    Select-Object -First 12 ProcessName,Id,MainWindowTitle | Format-Table -AutoSize
$paths = @('C:\Games\Need for Speed Underground\speed.exe',
    'C:\Program Files (x86)\EA GAMES\Need for Speed Underground\speed.exe',
    'C:\Program Files\EA GAMES\Need for Speed Underground\speed.exe')
foreach ($file in $paths) {
    if (Test-Path -LiteralPath $file -PathType Leaf) { "INSTALLED_EXE=$file" }
}
