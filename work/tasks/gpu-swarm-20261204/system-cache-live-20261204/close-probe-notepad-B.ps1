$ErrorActionPreference = 'Stop'
if ($env:COMPUTERNAME -ne 'REDACTED') { throw 'Unexpected host' }
$testPid = 10336
$process = Get-Process -Id $testPid -ErrorAction SilentlyContinue
if (!$process) { 'PROBE_NOTEPAD_ALREADY_CLOSED'; return }
if ($process.ProcessName -ne 'Notepad' -or $process.StartTime.ToString('yyyy-MM-dd HH:mm:ss') -ne '2026-12-04 21:02:35') {
    throw 'Notepad PID does not match the process started in phase A'
}
$other = @(Get-Process Notepad -ErrorAction SilentlyContinue | Where-Object Id -ne $testPid)
if ($other.Count) { throw 'An additional Notepad process is open' }

$name = 'elish-close-probe-' + [Guid]::NewGuid().ToString('N')
$script = @'
$process = Get-Process -Id 10336 -ErrorAction SilentlyContinue
if ($process -and $process.ProcessName -eq 'Notepad' -and
    $process.StartTime.ToString('yyyy-MM-dd HH:mm:ss') -eq '2026-12-04 21:02:35') {
    $process.CloseMainWindow() | Out-Null
}
'@
$data = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($script))
$action = New-ScheduledTaskAction -Execute "$env:WINDIR\System32\WindowsPowerShell\v1.0\powershell.exe" -Argument "-NoProfile -NonInteractive -WindowStyle Hidden -EncodedCommand $data"
$principal = New-ScheduledTaskPrincipal -UserId 'user' -LogonType Interactive -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries
Register-ScheduledTask -TaskName $name -Action $action -Principal $principal -Settings $settings | Out-Null
try {
    Start-ScheduledTask -TaskName $name
    for ($i = 0; $i -lt 24 -and (Get-Process -Id $testPid -ErrorAction SilentlyContinue); $i++) { Start-Sleep -Milliseconds 250 }
    if (Get-Process -Id $testPid -ErrorAction SilentlyContinue) { throw 'Notepad is still open. Check for a save prompt.' }
    'PROBE_NOTEPAD_CLOSED'
} finally { Unregister-ScheduledTask -TaskName $name -Confirm:$false }
