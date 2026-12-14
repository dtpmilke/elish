param([switch]$StartGate, [ValidateRange(1,3)][int]$DiagnosticTrials = 1, [switch]$MemoryTrace, [switch]$BoundedTrace,
      [ValidateSet('Windows','Launcher','Loader','Link','Steady')][string]$WindowControl)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
if ($env:COMPUTERNAME -ne 'REDACTED') { throw 'Unexpected host' }
$cache = Get-ItemPropertyValue -LiteralPath 'HKLM:\SOFTWARE\QCOM\Drivers\DxKMD\GRAPHICS' -Name EnableSystemCache
if ($cache -ne 1 -or (Get-Process -Name Speed -ErrorAction SilentlyContinue)) { throw 'Unexpected cache or game state' }
$status = wpr.exe -status | Out-String
if ($LASTEXITCODE -ne 0 -or $status -notmatch '(?im)^\s*WPR is not recording\s*$') { throw 'WPR is not idle' }
$exe = Join-Path $PSScriptRoot 'context-control-x86.exe'
if ($WindowControl -ne 'Launcher' -and (Get-FileHash -LiteralPath $exe).Hash -ne 'E9880A1F98FFE924C03612AB094CAACAEAFE6F712E38165D5176825A201E32C7') { throw 'Probe hash mismatch' }
$importExe = Join-Path $PSScriptRoot 'context-control-import-x86.exe'
if ($WindowControl -eq 'Link' -and (Get-FileHash -LiteralPath $importExe).Hash -ne '') { throw 'Import probe hash mismatch' }
$trace = Join-Path $PSScriptRoot 'gpu.etl'
if (Test-Path -LiteralPath $trace) { throw 'A trace already exists in the staging directory' }
$principal = New-ScheduledTaskPrincipal -UserId 'user' -LogonType Interactive -RunLevel Limited
$deadlineSeconds = if ($WindowControl -eq 'Steady') {85} else {32}
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Seconds ($deadlineSeconds + 13))

$session = $null
if ($WindowControl -or $BoundedTrace) {
    $session = 'ElishWindowControl-' + [guid]::NewGuid().ToString('N')
    logman.exe create trace $session -p Microsoft-Windows-DxgKrnl 0x841 5 -f bincirc -max 64 -bs 64 -nb 16 64 -o $trace -ets
} elseif ($MemoryTrace) {
    wpr.exe -start GPU
} else {
    wpr.exe -start GPU -filemode -recordtempto $PSScriptRoot
}
if ($LASTEXITCODE -ne 0) { throw 'Could not start GPU trace' }
try {
    if ($StartGate) {
        $gate = Join-Path $PSScriptRoot 'start-probe'
        if (Test-Path -LiteralPath $gate) { throw 'The probe gate already exists' }
        'CONTEXT_CAPTURE_READY'
        $deadline = [Diagnostics.Stopwatch]::StartNew()
        while ($deadline.Elapsed.TotalSeconds -lt 120 -and !(Test-Path -LiteralPath $gate)) {
            Start-Sleep -Milliseconds 100
        }
        if (!(Test-Path -LiteralPath $gate)) { throw 'The probe gate timed out' }
    }
    $trials = switch ($WindowControl) {
        'Launcher' { 'launcher-1' }
        'Windows' { 'windows-1'; 'single-1' }
        'Loader' { 'windows-1'; 'loader-2' }
        'Link' { 'single-1'; 'single-2'; 'single-3' }
        'Steady' { 'single60-1' }
        default { 'single-1'; 'alternate-2'; 'single-3' }
    }
    if ($WindowControl -eq 'Launcher') {
        "LAUNCHER_IDLE_BEGIN=$([DateTimeOffset]::Now.ToString('o'))"
        'LAUNCHER_IDLE_DWM_PIDS=' + ((Get-Process -Name dwm -ErrorAction SilentlyContinue).Id -join ',')
        Start-Sleep -Seconds 4
        "LAUNCHER_IDLE_END=$([DateTimeOffset]::Now.ToString('o'))"
    }
    if ($StartGate -or $PSBoundParameters.ContainsKey('DiagnosticTrials')) {
        $trials = $trials | Select-Object -First $DiagnosticTrials
    }
    foreach ($trial in $trials) {
        $mode = $trial.Split('-')[0]
        $trialExe = if ($WindowControl -eq 'Link' -and $trial -eq 'single-2') { $importExe } else { $exe }
        $task = 'elish-context-control-' + [guid]::NewGuid().ToString('N')
        $runLog = Join-Path $PSScriptRoot "$trial.txt"
        $done = Join-Path $PSScriptRoot "$trial.done"
        $code = if ($WindowControl -eq 'Launcher') {
            '$ErrorActionPreference="Stop"; $stamp=[DateTime]::UtcNow.ToFileTimeUtc().ToString("x16"); ' +
            "Set-Content -LiteralPath '$runLog' -Encoding UTF8 -Value ('LAUNCHER_READY frame=0x00000000 slot=A filetime_utc=0x'+`$stamp); " +
            "Start-Sleep -Seconds 4; Add-Content -LiteralPath '$runLog' -Encoding UTF8 -Value 'PASS launcher-only control'; " +
            "[IO.File]::WriteAllText('$done','0')"
        } else {
            '$ErrorActionPreference="Stop"; ' + "& '$trialExe' $mode | Set-Content -LiteralPath '$runLog' -Encoding UTF8; " +
                "[IO.File]::WriteAllText('$done',[string]`$LASTEXITCODE)"
        }
        $encoded = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($code))
        $action = New-ScheduledTaskAction -Execute "$env:WINDIR\System32\WindowsPowerShell\v1.0\powershell.exe" -Argument "-NoProfile -NonInteractive -WindowStyle Hidden -EncodedCommand $encoded"
        $registered = $false
        $trialPassed = $false
        try {
            Register-ScheduledTask -TaskName $task -Action $action -Principal $principal -Settings $settings | Out-Null
            $registered = $true
            "CONTEXT_TRIAL_START=$trial AT=$([DateTimeOffset]::Now.ToString('o'))"
            if ($WindowControl -eq 'Link') { 'D3D9_LINK_MODE=' + $(if ($trial -eq 'single-2') {'implicit'} else {'explicit'}) }
            if ($WindowControl -or $BoundedTrace) { 'DWM_PIDS_BEFORE=' + ((Get-Process -Name dwm -ErrorAction SilentlyContinue).Id -join ',') }
            Start-ScheduledTask -TaskName $task
            $wait = [Diagnostics.Stopwatch]::StartNew()
            while ($wait.Elapsed.TotalSeconds -lt $deadlineSeconds -and !(Test-Path -LiteralPath $done)) { Start-Sleep -Milliseconds 300 }
            if (Test-Path -LiteralPath $done) {
                Get-Content -LiteralPath $runLog | Where-Object {$_ -notmatch '^FRAME_(BEGIN|OK)'}
                $exitCode = Get-Content -LiteralPath $done -Raw
                $trialPassed = $exitCode -eq '0'
                'CONTEXT_TRIAL_EXIT=' + $trial + ' CODE=' + $exitCode
            } else {
                'CONTEXT_TRIAL_TIMEOUT=' + $trial
                Stop-ScheduledTask -TaskName $task
            }
            if ($WindowControl -or $BoundedTrace) { 'DWM_PIDS_AFTER=' + ((Get-Process -Name dwm -ErrorAction SilentlyContinue).Id -join ',') }
            "CONTEXT_TRIAL_END=$trial AT=$([DateTimeOffset]::Now.ToString('o'))"
        } finally {
            if ($registered) { Unregister-ScheduledTask -TaskName $task -Confirm:$false }
        }
        if ($WindowControl -and !$trialPassed) { break }
        Start-Sleep -Seconds 2
    }
} finally {
    if ($session) { logman.exe stop $session -ets }
    else { wpr.exe -stop $trace 'elish p2j D3D9On12 context control' }
    if ($LASTEXITCODE -ne 0) { throw 'Could not save context-control ETL' }
}
foreach ($path in @($trace) + @(Get-ChildItem -LiteralPath $PSScriptRoot -Filter '*.txt' | Select-Object -ExpandProperty FullName)) {
    $item = Get-Item -LiteralPath $path
    'ARTIFACT={0} SHA256={1} BYTES={2}' -f $item.Name,(Get-FileHash -LiteralPath $path).Hash,$item.Length
}

