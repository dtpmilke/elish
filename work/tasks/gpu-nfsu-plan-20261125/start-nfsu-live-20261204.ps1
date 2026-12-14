$ErrorActionPreference = 'Stop'
if ($env:COMPUTERNAME -ne 'REDACTED' -or $env:USERNAME -ne 'user') { throw 'Unexpected host or account' }
$game = 'C:\Program Files (x86)\EA GAMES\Need for Speed Underground\Speed.exe'
if ((Get-FileHash -LiteralPath $game).Hash -ne 'C0FAD450912952F53809A54690D235AA8B4E25B9F46650693C7CBEE1B4C074B7') {
    throw 'Unexpected Speed.exe hash'
}
$console = @(Get-Process explorer | Where-Object SessionId -ne 0 | Select-Object -ExpandProperty SessionId -Unique)
if ($console.Count -ne 1) { throw 'Interactive Windows session not identified' }
if (Get-Process Speed -ErrorAction SilentlyContinue) { throw 'NFSU already running' }
$tag = 'elish-nfsu-live-' + [Guid]::NewGuid().ToString('N')
$action = New-ScheduledTaskAction -Execute $game -WorkingDirectory (Split-Path -Parent $game)
$principal = New-ScheduledTaskPrincipal -UserId 'user' -LogonType Interactive -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit ([TimeSpan]::Zero)
$registered = $false
try {
    Register-ScheduledTask -TaskName $tag -Action $action -Principal $principal -Settings $settings | Out-Null
    $registered = $true
    "NFSU_LAUNCH_AT=$([DateTimeOffset]::Now.ToString('o'))"
    Start-ScheduledTask -TaskName $tag
    for ($i=0; $i -lt 24; $i++) {
        $started = @(Get-CimInstance Win32_Process -Filter "Name='Speed.exe'" | Where-Object { $_.SessionId -eq $console[0] -and $_.ExecutablePath -eq $game })
        if ($started) { break }
        Start-Sleep -Milliseconds 500
    }
    if ($started.Count -eq 1) {
        "NFSU_PID=$($started[0].ProcessId) SESSION=$($started[0].SessionId)"
        # Leave the task registered while the game is running. It will be removed after the capture.
        "NFSU_TASK=$tag"
    } else {
        $info = Get-ScheduledTaskInfo -TaskName $tag
        "NFSU_PROCESS_UNCONFIRMED TASK_RESULT=$($info.LastTaskResult)"
    }
} finally {
    if ($registered -and !$started) { Unregister-ScheduledTask -TaskName $tag -Confirm:$false }
}
