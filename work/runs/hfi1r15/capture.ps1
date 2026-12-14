param([Parameter(Mandatory)][ValidatePattern('^[a-f0-9]{32}$')][string]$Run,
      [Parameter(Mandatory)][ValidatePattern('^[a-fA-F0-9]{64}$')][string]$ProbeSHA256)
$logonTaskUtc = [DateTime]::UtcNow.ToString('o')
$ErrorActionPreference = 'Stop'
if ((Split-Path $PSScriptRoot -Leaf) -cne "r15-$Run") { throw 'Run path mismatch' }
$sessionId = [Diagnostics.Process]::GetCurrentProcess().SessionId
if (!$sessionId) { throw 'Interactive desktop required' }
. "$PSScriptRoot/gate.ps1"
$out = Join-Path $PSScriptRoot 'result'
$bootId = (Get-CimInstance Win32_OperatingSystem).LastBootUpTime.ToUniversalTime().ToString('o')
$logger = "ElishFrame15-$Run"
$probe = Join-Path $PSScriptRoot 'frame-series-arm64.exe'
function Publish([string]$name,[string]$value) {
    $bytes = [Text.Encoding]::UTF8.GetBytes($value)
    $temp = "$out/$name.tmp"
    $stream = [IO.File]::Open($temp,'CreateNew','Write','Read')
    try { $stream.Write($bytes,0,$bytes.Length); $stream.Flush($true) } finally { $stream.Dispose() }
    [IO.File]::Move($temp,"$out/$name")
}
function Save-Dwm([string]$label) {
    $rows = @(Get-Process dwm -ErrorAction SilentlyContinue | ForEach-Object {
        [ordered]@{pid=$_.Id; session=$_.SessionId; image=$_.ProcessName; start_utc=$_.StartTime.ToUniversalTime().ToString('o')}
    })
    Publish "dwm-$label.json" (ConvertTo-Json -InputObject $rows)
}
function Test-ActiveFile {
    $active = Get-EtwTraceSession -Name $logger -ErrorAction SilentlyContinue
    if (!$active -or $active.Name -ine $logger) { return $false }
    $path = $active.LocalFilePath -replace '^\\\?\?\\', '' -replace '^\\\\\?\\', ''
    if (!$path -or ![IO.Path]::IsPathRooted($path)) { return $false }
    [IO.Path]::GetFullPath($path) -ieq [IO.Path]::GetFullPath($receipt.etl)
}

$wait = [Diagnostics.Stopwatch]::StartNew()
while (!($receipt = Read-R15BootReceipt $out $Run $bootId)) {
    if ([IO.File]::Exists("$out/boot-started.json") -or $wait.Elapsed.TotalSeconds -ge 90) {
        # Report this logon separately; recovery Windows must preserve the trial's result.
        $skipped = [ordered]@{run=$Run; boot_utc=$bootId; utc=[datetime]::UtcNow.ToString('o'); reason='No matching startup receipt'}
        $skipped | ConvertTo-Json -Compress | Set-Content "$out/logon-skipped-$([guid]::NewGuid().ToString('N')).json" -Encoding UTF8
        return
    }
    Start-Sleep -Milliseconds 250
}
try {
    $claim = [IO.File]::Open("$out/series.claim",'CreateNew','Write','None')
    $claim.Dispose()
} catch [IO.IOException] {
    if ([IO.File]::Exists("$out/series.claim")) { return }
    throw
}

$code = 1
$wait.Restart()
$observed = [Diagnostics.Stopwatch]::StartNew()
try {
    if ((Get-FileHash -LiteralPath $probe).Hash -ne $ProbeSHA256) { throw 'Probe SHA-256 mismatch' }
    $prefix = 1MB
    do {
        $proof = Invoke-R15DiskGate -Run $Run -BootId $bootId -ResultDir $out -PrefixLimit $prefix
        if ($proof) { break }
        if ($wait.Elapsed.TotalSeconds -ge 90) { throw 'No decoded DxgKrnl event from this boot and logger on disk' }
        $prefix = [Math]::Min([long]512MB, [long]$prefix * 2)
        Start-Sleep -Milliseconds 750
    } while ($true)
    Publish 'disk-proof.json' (ConvertTo-Json $proof -Compress)
    if ([datetimeoffset]$proof.trace_started_utc -gt [datetimeoffset]$logonTaskUtc) {
        throw "ETW began at $($proof.trace_started_utc) after interactive task entry $logonTaskUtc"
    }

    # A former file logger can leave a readable ETL; require a running session as well.
    if (!(Test-ActiveFile)) { throw 'Boot ETW session/file no longer active' }
    $observed.Restart()
    $csrss = @(Get-Process csrss -ErrorAction SilentlyContinue | Where-Object SessionId -eq $sessionId)
    $csrssPid = if ($csrss.Count -eq 1) { $csrss[0].Id } else { $null }
    $started = [ordered]@{run=$Run; logger=$logger; session=$logger; desktop_session=$sessionId
                          csrss_pid=$csrssPid; boot_utc=$bootId; utc=[DateTime]::UtcNow.ToString('o')
                          boot_task_utc=$receipt.utc; logon_task_utc=$logonTaskUtc; trace_started_utc=$proof.trace_started_utc
                          disk_proof='disk-proof.json'; event_id=$proof.event_id
                          etl=$receipt.etl; minimum_seconds=150}
    Publish 'started.json' (ConvertTo-Json $started -Compress)
    Save-Dwm before
    $child = Start-Process -FilePath $probe -WorkingDirectory $out -PassThru -NoNewWindow -ArgumentList ('"' + $out + '"') -RedirectStandardOutput "$out/stdout.log" -RedirectStandardError "$out/stderr.log"
    # Keep the process handle open until Windows PowerShell reads the exit code.
    $null = $child.Handle
    Publish 'series.pid' ([string]$child.Id)
    if (!$child.WaitForExit(120000)) {
        if (!$child.HasExited) { $child.Kill() }
        $child.WaitForExit()
        throw 'Probe exceeded 120 seconds'
    }
    $code = $child.ExitCode
    if ($null -eq $code) { throw 'Probe ended without a readable exit code' }
    Publish 'probe-ended.txt' ([string]$code)
    Save-Dwm after
} catch {
    Publish 'capture-error.txt' $_.Exception.Message
    $code = 1
} finally {
    if ([IO.File]::Exists("$out/first-gap.txt")) {
        $clock = [Diagnostics.Stopwatch]::StartNew()
        while (![IO.File]::Exists("$out/observer.done") -and $clock.Elapsed.TotalSeconds -lt 120) {
            Start-Sleep -Milliseconds 50
        }
    }
    $remaining = 150000 - $observed.ElapsedMilliseconds
    if ($remaining -gt 0) { Start-Sleep -Milliseconds ([int]$remaining) }
    try {
        if (!(Test-ActiveFile)) { throw 'Boot ETW session/file no longer active at stop' }
        Stop-EtwTraceSession -Name $logger -ErrorAction Stop
        Publish 'etw-stop.txt' $logger
    } catch {
        Publish 'etw-stop-error.txt' $_.Exception.Message
        $code = 1
    }
    Publish 'exit.txt' ([string]$code)
}
exit $code
