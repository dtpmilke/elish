$ErrorActionPreference = 'Stop'
if ($env:COMPUTERNAME -ne 'REDACTED' -or $env:USERNAME -ne 'user') { throw 'Unexpected host or account' }
$game = 'C:\Program Files (x86)\EA GAMES\Need for Speed Underground\Speed.exe'
if ((Get-FileHash -LiteralPath $game).Hash -ne 'C0FAD450912952F53809A54690D235AA8B4E25B9F46650693C7CBEE1B4C074B7') {
    throw 'Unexpected Speed.exe hash'
}
$console = @(Get-Process explorer | Where-Object SessionId -ne 0 | Select-Object -ExpandProperty SessionId -Unique)
if ($console.Count -ne 1) { throw 'Interactive Windows session not identified' }
if (Get-Process Speed -ErrorAction SilentlyContinue) { throw 'NFSU already running' }
$tag = 'elish-nfsu-borderless-' + [Guid]::NewGuid().ToString('N')
$action = New-ScheduledTaskAction -Execute $game -WorkingDirectory (Split-Path -Parent $game)
$principal = New-ScheduledTaskPrincipal -UserId 'user' -LogonType Interactive -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit ([TimeSpan]::Zero)
$ini=Join-Path (Split-Path -Parent $game) 'scripts\NFSUnderground.WidescreenFix.ini'
$backup="$ini.elish-20261204-backup"
$stage="$ini.elish-20261204-stage"
$originalHash='21074E7C95C247FDAADB5058E07666F18F95FDD7AB8CFFB789A1F86D58D13B8C'
if ((Get-FileHash -LiteralPath $ini).Hash -ne $originalHash -or (Test-Path -LiteralPath $backup) -or (Test-Path -LiteralPath $stage)) {
    throw 'Unexpected INI or an existing backup'
}
$encoding=[Text.Encoding]::GetEncoding(28591)
$original=[IO.File]::ReadAllBytes($ini)
$config=$encoding.GetString($original)
$pattern='(?m)^(\s*WindowedMode\s*=\s*)0(?=\s*;)'
if ([regex]::Matches($config,$pattern).Count -ne 1) { throw 'Expected one WindowedMode=0' }
$modified=[regex]::Replace($config,$pattern,'${1}4')
$configChanged=$false
$registered = $false
try {
    Register-ScheduledTask -TaskName $tag -Action $action -Principal $principal -Settings $settings | Out-Null
    $registered = $true
    "NFSU_LAUNCH_AT=$([DateTimeOffset]::Now.ToString('o'))"
    [IO.File]::WriteAllBytes($stage,$encoding.GetBytes($modified))
    [IO.File]::Replace($stage,$ini,$backup)
    $configChanged=$true
    if ((Get-FileHash -LiteralPath $backup).Hash -ne $originalHash) { throw 'Backup hash mismatch' }
    'WINDOWEDMODE_TEST=4'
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
        Start-Sleep -Seconds 20
    } else {
        $info = Get-ScheduledTaskInfo -TaskName $tag
        "NFSU_PROCESS_UNCONFIRMED TASK_RESULT=$($info.LastTaskResult)"
    }
} finally {
    if ($configChanged) {
        if ((Get-FileHash -LiteralPath $backup).Hash -ne $originalHash) { throw 'Cannot safely restore edited INI' }
        [IO.File]::Replace($backup,$ini,$stage)
        Remove-Item -LiteralPath $stage
        if ((Get-FileHash -LiteralPath $ini).Hash -ne $originalHash) { throw 'INI restore hash mismatch' }
        "ORIGINAL_INI_RESTORED=$originalHash"
    }
    if ($registered -and !$started) { Unregister-ScheduledTask -TaskName $tag -Confirm:$false }
}
