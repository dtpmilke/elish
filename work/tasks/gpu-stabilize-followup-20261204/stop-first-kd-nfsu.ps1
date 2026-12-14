$ErrorActionPreference = 'Stop'
if ($env:COMPUTERNAME -ne 'REDACTED') { throw 'Unexpected host' }
$name = 'elish-nfsu-live-b428a85972fc41878f95ea5ff7c718bc'
$game = 'C:\Program Files (x86)\EA GAMES\Need for Speed Underground\Speed.exe'
$task = Get-ScheduledTask -TaskName $name -ErrorAction SilentlyContinue
$process = @(Get-CimInstance Win32_Process -Filter "Name='Speed.exe'")
if ($process.Count -gt 1 -or ($process.Count -eq 1 -and
    ($process[0].ProcessId -ne 6188 -or $process[0].ExecutablePath -ne $game -or
     [Math]::Abs(($process[0].CreationDate - [datetime]'2026-12-04T22:11:41').TotalSeconds) -gt 15))) {
    throw 'Only the first launched test process may be stopped'
}
if ($process.Count) {
    if (!$task -or $task.Actions.Count -ne 1 -or $task.Actions[0].Execute -ne $game) { throw 'Test task ownership mismatch' }
    Stop-ScheduledTask -TaskName $name
    for ($i = 0; $i -lt 16 -and (Get-Process -Id 6188 -ErrorAction SilentlyContinue); $i++) { Start-Sleep -Milliseconds 250 }
    if (Get-Process -Id 6188 -ErrorAction SilentlyContinue) { throw 'Test game did not stop' }
}
if ($task) { Unregister-ScheduledTask -TaskName $name -Confirm:$false }
'FIRST_TEST_TASK_STOPPED'
