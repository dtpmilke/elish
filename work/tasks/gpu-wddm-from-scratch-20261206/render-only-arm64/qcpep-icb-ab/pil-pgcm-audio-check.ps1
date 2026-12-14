$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
if ($env:COMPUTERNAME -ne 'EL' -or $env:PROCESSOR_ARCHITECTURE -ne 'ARM64') { throw 'Unexpected tablet identity.' }

$device = Get-PnpDevice -InstanceId 'ACPI\ELSH3541\0' -PresentOnly
$driver = Get-CimInstance Win32_SystemDriver -Filter "Name='elishwav'"
$endpoints = @(Get-PnpDevice -Class AudioEndpoint -PresentOnly | Where-Object { $_.FriendlyName -match 'elish' -and $_.Status -eq 'OK' })
"AUDIO_PNP=$($device.Status) ELISHWAV=$($driver.State) ELISH_ENDPOINTS=$($endpoints.Count)"
if ($device.Status -ne 'OK' -or $driver.State -ne 'Running' -or !$endpoints.Count) { throw 'Audio endpoint is not ready.' }

$session = Get-Process explorer -IncludeUserName | Where-Object { $_.SessionId -ne 0 -and $_.UserName -eq "$env:USERDOMAIN\$env:USERNAME" } | Select-Object -First 1
if (!$session) { throw 'No matching interactive Windows desktop to test audio.' }
$taskName = 'ElishPgcmAudioCheck20261208'
if (Get-ScheduledTask -TaskName $taskName -ErrorAction SilentlyContinue) { throw 'Test task name is already in use.' }
$log = Join-Path $env:TEMP ('ElishPgcmAudio-' + [Guid]::NewGuid().ToString('N') + '.log')
$path = $log.Replace("'","''")
$code = @"
try {
    `$wav = Join-Path `$env:windir 'Media\Windows Notify System Generic.wav'
    `$player = New-Object System.Media.SoundPlayer `$wav
    try { `$player.Load(); `$player.PlaySync() } finally { `$player.Dispose() }
    [IO.File]::WriteAllText('$path','AUDIO_PLAYBACK_CALL_COMPLETED')
} catch { [IO.File]::WriteAllText('$path','AUDIO_PLAYBACK_ERROR=' + `$_.Exception.Message); exit 1 }
"@
$encoded = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($code))
$action = New-ScheduledTaskAction -Execute "$env:SystemRoot\System32\WindowsPowerShell\v1.0\powershell.exe" -Argument "-NoProfile -WindowStyle Hidden -EncodedCommand $encoded"
$principal = New-ScheduledTaskPrincipal -UserId $session.UserName -LogonType Interactive
Register-ScheduledTask -TaskName $taskName -Action $action -Principal $principal | Out-Null
try {
    Start-ScheduledTask -TaskName $taskName
    for ($i = 0; $i -lt 20 -and !(Test-Path -LiteralPath $log); $i++) { Start-Sleep -Milliseconds 500 }
    if (!(Test-Path -LiteralPath $log)) { throw 'The interactive playback test did not report back.' }
    $result = Get-Content -LiteralPath $log -Raw
    $result
    if ($result -ne 'AUDIO_PLAYBACK_CALL_COMPLETED') { throw 'The interactive playback call failed.' }
} finally {
    Unregister-ScheduledTask -TaskName $taskName -Confirm:$false
    if (Test-Path -LiteralPath $log) { Remove-Item -LiteralPath $log }
}
