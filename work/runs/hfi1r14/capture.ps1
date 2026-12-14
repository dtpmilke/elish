param([Parameter(Mandatory)][ValidatePattern('^[a-f0-9]{32}$')][string]$Run,
      [Parameter(Mandatory)][ValidatePattern('^[a-fA-F0-9]{64}$')][string]$ProbeSHA256)
$ErrorActionPreference = 'Stop'
if ((Split-Path $PSScriptRoot -Leaf) -ne "r14-$Run") { throw 'Run path mismatch' }
$sessionId = [Diagnostics.Process]::GetCurrentProcess().SessionId
if (!$sessionId) { throw 'Interactive desktop required' }
$out = Join-Path $PSScriptRoot 'result'
# A second logon, including the service boot after a crash, cannot overwrite this recording.
if ([IO.Directory]::Exists($out)) { return }
# The service/recovery Windows can still have this logon trigger after a crash.
# Use the same one-shot debug entry verified by hfi1r10/arm-control.ps1.
$expectedBoot = '{69680f4d-d8d9-11f1-a795-000000005aad}'
$bcd = & bcdedit.exe /enum '{current}' /v
$bcdExit = $LASTEXITCODE
$identityRows = @($bcd | Where-Object {$_ -match '^\s*[^{}]+?\s+\{[0-9a-fA-F-]{36}\}\s*$'})
$activeBoot = if ($identityRows.Count) { [regex]::Match($identityRows[0],'\{[0-9a-fA-F-]{36}\}').Value }
$debugBoot = $bcdExit -eq 0 -and $activeBoot -eq $expectedBoot
$bootEvidence = 'current_bcd'
if ($bcdExit -ne 0) {
    $options = (Get-ItemProperty -LiteralPath 'HKLM:/SYSTEM/CurrentControlSet/Control' -Name SystemStartOptions).SystemStartOptions -split '\s+'
    $debugBoot = ($options -contains 'DEBUG') -and ($options -contains 'DEBUGPORT=NET') -and ($options -notcontains 'NODEBUG')
    $bootEvidence = 'kernel_start_options'
}
if (!$debugBoot) {
    $skip = [ordered]@{run=$Run; active_boot=$activeBoot; bcd_exit=$bcdExit; utc=[DateTime]::UtcNow.ToString('o')}
    $skip | ConvertTo-Json -Compress | Set-Content "$PSScriptRoot/skipped-boot-$PID.json" -Encoding UTF8
    return
}
$null = New-Item -ItemType Directory -Path $out -ErrorAction Stop
$logger = "ElishFrame14-$Run"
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
$providers = @(
    '{802ec45a-1e99-4b83-9920-87c98277ba9d} 0x8000041 5'
    '{ca11c036-0102-4a2d-a6ad-f03cfed5d3c9} 0xffffffffffffffff 5'
    '{8c416c79-d49b-4f01-a467-e56d3aa8234c} 0x1000 5'
    '{9e9bba3c-2e38-40cb-99f4-9e8281425164} 0x81 5'
    '{22fb2cd6-0e7b-422b-a0c7-2fad1fd0e716} 0x10 5'
    '{c907307d-3a84-4f16-b826-e274b2a1fc61} 0x1 4'
)
$providers | Set-Content "$out/providers.txt" -Encoding ascii
$active = $false
$code = 1
try {
    & logman.exe create trace $logger -ets -o "$out/frame.etl" -pf "$out/providers.txt" -bs 64 -nb 32 128 -ft 00:00:01 -f bin -max 512 > "$out/etw-create.txt"
    if ($LASTEXITCODE) { throw "ETW create exit $LASTEXITCODE" }
    $active = $true
    & logman.exe query $logger -ets > "$out/etw-query.txt"
    if ($LASTEXITCODE) { throw "ETW query exit $LASTEXITCODE" }
    $observed = [Diagnostics.Stopwatch]::StartNew()
    $csrss = @(Get-Process csrss -ErrorAction SilentlyContinue | Where-Object SessionId -eq $sessionId)
    $csrssPid = if ($csrss.Count -eq 1) { $csrss[0].Id } else { $null }
    $started = [ordered]@{run=$Run; session=$logger; logger=$logger; desktop_session=$sessionId;
                          csrss_pid=$csrssPid; boot_entry=$activeBoot; boot_evidence=$bootEvidence; minimum_seconds=150; utc=[DateTime]::UtcNow.ToString('o')}
    Publish 'started.json' (ConvertTo-Json $started -Compress)
    Save-Dwm before
    if ((Get-FileHash -LiteralPath $probe).Hash -ne $ProbeSHA256) { throw 'Probe SHA-256 mismatch' }
    Start-Sleep -Seconds 5
    $child = Start-Process -FilePath $probe -WorkingDirectory $out -PassThru -NoNewWindow -ArgumentList ('"' + $out + '"') -RedirectStandardOutput "$out/stdout.log" -RedirectStandardError "$out/stderr.log"
    Publish 'series.pid' ([string]$child.Id)
    if (!$child.WaitForExit(120000)) { throw 'Probe still active after 120 seconds' }
    $code = $child.ExitCode
    Publish 'probe-ended.txt' ([string]$code)
    Save-Dwm after
} catch {
    Publish 'capture-error.txt' $_.Exception.Message
    $code = 1
} finally {
    if ($active) {
        if ([IO.File]::Exists("$out/first-gap.txt")) {
            $clock = [Diagnostics.Stopwatch]::StartNew()
            while (![IO.File]::Exists("$out/observer.done") -and $clock.Elapsed.TotalSeconds -lt 120) {
                Start-Sleep -Milliseconds 50
            }
        }
        if ($observed -and ($code -in @(0,2) -or [IO.File]::Exists("$out/first-gap.txt"))) {
            $remaining = 150000 - $observed.ElapsedMilliseconds
            if ($remaining -gt 0) { Start-Sleep -Milliseconds ([int]$remaining) }
        }
        & logman.exe stop $logger -ets > "$out/etw-stop.txt"
        if ($LASTEXITCODE) {
            Publish 'etw-stop-error.txt' "ETW stop exit $LASTEXITCODE"
            $code = 1
        }
    }
    Publish 'exit.txt' ([string]$code)
}
exit $code
