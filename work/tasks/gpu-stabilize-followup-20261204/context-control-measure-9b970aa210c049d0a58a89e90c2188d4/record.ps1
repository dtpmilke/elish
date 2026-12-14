param([switch]$StartGate, [ValidateRange(1,3)][int]$DiagnosticTrials = 1, [switch]$MemoryTrace)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
if ($env:COMPUTERNAME -ne 'REDACTED') { throw 'Unexpected host' }
$cache = Get-ItemPropertyValue -LiteralPath 'HKLM:\SOFTWARE\QCOM\Drivers\DxKMD\GRAPHICS' -Name EnableSystemCache
if ($cache -ne 1 -or (Get-Process -Name Speed -ErrorAction SilentlyContinue)) { throw 'Unexpected cache or game state' }
$status = wpr.exe -status | Out-String
if ($LASTEXITCODE -ne 0 -or $status -notmatch '(?im)^\s*WPR is not recording\s*$') { throw 'WPR is not idle' }
$exe = Join-Path $PSScriptRoot 'context-control-x86.exe'
if ((Get-FileHash -LiteralPath $exe).Hash -ne '96D7C5CC3B05DB8D273D75F54318D84A0611A3A91C04D464FAC2342A9AEF3247') { throw 'Probe hash mismatch' }
$trace = Join-Path $PSScriptRoot 'gpu.etl'
if (Test-Path -LiteralPath $trace) { throw 'A trace already exists in the staging directory' }
$principal = New-ScheduledTaskPrincipal -UserId 'user' -LogonType Interactive -RunLevel Limited
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Seconds 45)

if ($MemoryTrace) {
    wpr.exe -start GPU
} else {
    wpr.exe -start GPU -filemode -recordtempto $PSScriptRoot
}
if ($LASTEXITCODE -ne 0) { throw 'Could not start WPR GPU' }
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
    $trials = @('single-1','alternate-2','single-3')
    if ($StartGate) { $trials = $trials | Select-Object -First $DiagnosticTrials }
    foreach ($trial in $trials) {
        $mode = $trial.Split('-')[0]
        $task = 'elish-context-control-' + [guid]::NewGuid().ToString('N')
        $runLog = Join-Path $PSScriptRoot "$trial.txt"
        $done = Join-Path $PSScriptRoot "$trial.done"
        $code = '$ErrorActionPreference="Stop"; ' + "& '$exe' $mode | Set-Content -LiteralPath '$runLog' -Encoding UTF8; " +
            "[IO.File]::WriteAllText('$done',[string]`$LASTEXITCODE)"
        $encoded = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($code))
        $action = New-ScheduledTaskAction -Execute "$env:WINDIR\System32\WindowsPowerShell\v1.0\powershell.exe" -Argument "-NoProfile -NonInteractive -WindowStyle Hidden -EncodedCommand $encoded"
        $registered = $false
        try {
            Register-ScheduledTask -TaskName $task -Action $action -Principal $principal -Settings $settings | Out-Null
            $registered = $true
            "CONTEXT_TRIAL_START=$trial AT=$([DateTimeOffset]::Now.ToString('o'))"
            Start-ScheduledTask -TaskName $task
            $wait = [Diagnostics.Stopwatch]::StartNew()
            while ($wait.Elapsed.TotalSeconds -lt 32 -and !(Test-Path -LiteralPath $done)) { Start-Sleep -Milliseconds 300 }
            if (Test-Path -LiteralPath $done) {
                Get-Content -LiteralPath $runLog | Where-Object {$_ -notmatch '^FRAME_(BEGIN|OK)'}
                'CONTEXT_TRIAL_EXIT=' + $trial + ' CODE=' + (Get-Content -LiteralPath $done -Raw)
            } else {
                'CONTEXT_TRIAL_TIMEOUT=' + $trial
                Stop-ScheduledTask -TaskName $task
            }
            "CONTEXT_TRIAL_END=$trial AT=$([DateTimeOffset]::Now.ToString('o'))"
        } finally {
            if ($registered) { Unregister-ScheduledTask -TaskName $task -Confirm:$false }
        }
        Start-Sleep -Seconds 2
    }
} finally {
    wpr.exe -stop $trace 'elish p2j D3D9On12 context control'
    if ($LASTEXITCODE -ne 0) { throw 'Could not save context-control ETL' }
}
foreach ($path in @($trace) + @(Get-ChildItem -LiteralPath $PSScriptRoot -Filter '*.txt' | Select-Object -ExpandProperty FullName)) {
    $item = Get-Item -LiteralPath $path
    'ARTIFACT={0} SHA256={1} BYTES={2}' -f $item.Name,(Get-FileHash -LiteralPath $path).Hash,$item.Length
}

