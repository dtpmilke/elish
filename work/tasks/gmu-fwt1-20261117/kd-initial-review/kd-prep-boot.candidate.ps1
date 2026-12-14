# kd-prep-boot.ps1 v3: "prepare for a debug boot" scenario (item 10).
#  1. validates the preset file (traps) BEFORE touching anything; g inside the preset is forbidden
#  2. clean wrapper start (or reuse a wrapper that is alive AND in no_debuggee unless -Fresh is requested)
#  3. checks no_debuggee, waits for the FIRST connection and the first stop (offsets taken after the start, never old log lines)
#  4. sends the preset line by line on that first stop (each line acked), then `bl`
#  5. g as a SEPARATE final step (skip with -NoGo)
#  6. writes <KdDir>\prep-report.json and prints a summary of exactly what was accepted
# Preset file: one kd command line per line; empty lines and lines starting with '#' are ignored.
# Exit: 37 live wrapper with stale status (nothing touched); 0 all accepted and g dispatched, 30 live session refused, 31 wrapper refused/failed to start, 32 no_debuggee not reached,
#       33 first stop timeout, 34 preset line failed (g NOT sent), 35 preset invalid, 36 g failed.
# ASCII-only file.
[CmdletBinding(PositionalBinding = $false)]
param(
    [string]$KdDir = '',
    [Parameter(Mandatory = $true)][string]$Preset,
    [int]$FirstStopTimeoutSeconds = 900,
    [int]$StartTimeoutSeconds = 60,
    [switch]$Fresh,
    [switch]$NoGo,
    [switch]$ContinueOnError,
    [string]$WrapperArgs = ''
)
$ToolRoot = [IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../../../../tools/kd-v3'))
. (Join-Path $ToolRoot 'kdv3-lib.ps1')
. (Join-Path $PSScriptRoot 'initial-stop-proof.ps1')
$root = Resolve-KdRoot $KdDir
New-Item -ItemType Directory -Path $root -Force | Out-Null
$report = [ordered]@{ StartedUtc = [DateTime]::UtcNow.ToString('o'); KdDir = $root; Preset = $Preset; PresetSha1 = $null; Outcome = 'init'; ExitCode = 0
    WrapperStarted = $false; BootId = 0; FirstStopLine = $null; Lines = @(); Accepted = 0; Rejected = 0; Breakpoints = ''; Go = $null; Message = '' }
function Finish {
    param([int]$Code, [string]$Outcome, [string]$Msg)
    $report.ExitCode = $Code; $report.Outcome = $Outcome; $report.Message = $Msg; $report.FinishedUtc = [DateTime]::UtcNow.ToString('o')
    try { Write-KdJsonAtomic (Join-Path $root 'prep-report.json') $report } catch {}
    Write-Host ("PREP {0}: {1} (accepted {2}, rejected {3})" -f $Outcome, $Msg, $report.Accepted, $report.Rejected)
    foreach ($l in $report.Lines) { Write-Host ("  [{0}] {1}" -f $l.Result, $l.Command) }
    exit $Code
}

# 1. preset validation
if (-not (Test-Path -LiteralPath $Preset -PathType Leaf)) { Finish 35 'preset_invalid' "preset file not found: $Preset" }
$report.PresetSha1 = (Get-FileHash -LiteralPath $Preset -Algorithm SHA1).Hash
$cmds = @(); $bad = @()
$n = 0
foreach ($raw in (Get-Content -LiteralPath $Preset)) {
    $n++
    $l = $raw.Trim()
    if (-not $l -or $l.StartsWith('#')) { continue }
    $c = Test-KdCommandLine -Line $l -Normalize
    if (-not $c.Ok) { $bad += ("line {0}: {1}" -f $n, ($c.Errors -join '; ')) } else { $cmds += $c.Command }
}
if ($bad.Count) { $report.Lines = @($bad | ForEach-Object { @{ Result = 'invalid'; Command = $_ } }); Finish 35 'preset_invalid' ('preset rejected, nothing was started: ' + ($bad -join ' | ')) }
if ($cmds.Count -eq 0) { Finish 35 'preset_invalid' 'preset has no commands' }

# 2. wrapper: reuse only a live no_debuggee wrapper, else clean start
$st = Get-KdStatus $root
# liveness = PID + start time (Get-KdStatus) AND the wrapper mutex; a stale heartbeat of a LIVE wrapper must not make prep move its files
if ($st.Verdict -eq 'status_stale' -or ((Test-KdWrapperMutex $root) -and -not $st.Alive)) {
    Finish 37 'wrapper_alive_status_unusable' "a kdwrap is alive for this kd dir (pid $($st.WrapperPid), verdict $($st.Verdict), mutex held) but its status is not fresh: NOTHING was moved or started; look at the wrapper first"
}
if ($st.Alive -and $st.EffectiveState -ne 'no_debuggee') {
    Finish 30 'live_session_refused' "wrapper is alive in state '$($st.EffectiveState)': prep needs no_debuggee"
}
if ($st.Alive -and $Fresh) {
    # The wrapper checks its own current state again on receipt. Do not kill it here.
    $stop = Join-Path $root 'stop'
    $previousPid = $st.WrapperPid
    try {
        $request = [IO.File]::Open($stop, [IO.FileMode]::CreateNew, [IO.FileAccess]::Write)
        $request.Dispose()
    } catch { Finish 37 'fresh_stop_not_sent' $_.Exception.Message }
    $deadline = [DateTime]::UtcNow.AddSeconds($StartTimeoutSeconds)
    do {
        Start-Sleep -Milliseconds 250
        $st = Get-KdStatus $root
        if ($st.Alive -and ($st.WrapperPid -ne $previousPid -or $st.State -notin @('no_debuggee', 'stopped'))) {
            Finish 30 'live_session_refused' "state changed to '$($st.EffectiveState)' while awaiting guarded stop"
        }
    } until ((-not $st.Alive -and -not (Test-KdWrapperMutex $root)) -or [DateTime]::UtcNow -ge $deadline)
    if ($st.Alive -or (Test-KdWrapperMutex $root) -or $st.State -ne 'stopped' -or
        $st.WrapperPid -ne $previousPid -or (Test-Path -LiteralPath $stop) -or $st.KdAlive) {
        Finish 37 'fresh_stop_unconfirmed' 'guarded stop was not confirmed; no replacement started'
    }
}
if (-not $st.Alive) {
    $ts = [DateTime]::Now.ToString('yyyyMMdd-HHmmss')
    $arch = Join-Path $root "archive-prep-$ts"
    foreach ($f in @('in.txt', 'break', 'stop', 'blocked-request.json', 'break-result.json', 'status.json', 'startup-refusal.json')) {
        $fp = Join-Path $root $f
        if (Test-Path -LiteralPath $fp) { New-Item -ItemType Directory -Path $arch -Force | Out-Null; Move-Item -LiteralPath $fp -Destination (Join-Path $arch $f) -Force }
    }
    $tk = Join-Path $root 'requests\tickets'
    if (Test-Path -LiteralPath $tk) { Get-ChildItem -LiteralPath $tk -Filter '*.ticket' | Remove-Item -Force -ErrorAction SilentlyContinue }
    $wrapper = Join-Path $ToolRoot 'kdwrap.ps1'
    $argl = "-NoProfile -ExecutionPolicy Bypass -File `"$wrapper`" -KdDir `"$root`" $WrapperArgs"
    $proc = Start-Process powershell -ArgumentList $argl -WindowStyle Hidden -PassThru
    $report.WrapperStarted = $true
    $dl = [DateTime]::UtcNow.AddSeconds($StartTimeoutSeconds)
    $ok = $false
    while ([DateTime]::UtcNow -lt $dl) {
        $ref = Read-KdJson (Join-Path $root 'startup-refusal.json')
        if ($ref -and [int]$ref.Pid -eq $proc.Id) { Finish 31 'wrapper_refused' ("kdwrap refused to start: " + $ref.Code + ' - ' + $ref.Message) }
        if ($proc.HasExited) { Finish 31 'wrapper_failed' "kdwrap exited with code $($proc.ExitCode) before reaching no_debuggee" }
        $s2 = Get-KdStatus $root
        if ($s2.Alive -and $s2.EffectiveState -eq 'no_debuggee' -and $s2.WrapperPid -eq $proc.Id) { $ok = $true; break }
        Start-Sleep -Milliseconds 300
    }
    if (-not $ok) { Finish 32 'no_debuggee_timeout' "wrapper did not reach no_debuggee within ${StartTimeoutSeconds}s" }
}
$st = Get-KdStatus $root
$report.BootId = $st.BootId
Write-Host "no_debuggee confirmed (boot $($st.BootId)); waiting for the first connection and stop"

# 3. first stop: only log text AFTER this token counts
$baseline = $st
$tok = Get-KdLogPos $root
$report.InitialStopBaseline = $baseline
$report.InitialStopStartToken = $tok
$report.NoDebuggeeConfirmedUtc = [DateTime]::UtcNow.ToString('o')
Write-KdJsonAtomic (Join-Path $root 'prep-report.json') $report
$w = Wait-KdLog -Root $root -Pattern 'Break instruction exception|nt!DebugService2|Breakpoint \d+ hit' -Token $tok -TimeoutSeconds $FirstStopTimeoutSeconds
$report.InitialStopWait = [ordered]@{ Found=$w.Found; Match=$w.Match; StartToken=$w.StartToken; EndToken=$w.Token }
Write-KdJsonAtomic (Join-Path $root 'prep-report.json') $report
if (-not $w.Found) { Finish 33 'first_stop_timeout' "no initial stop within ${FirstStopTimeoutSeconds}s" }
$report.FirstStopLine = $w.Match
$proof = Confirm-KdPrepInitialStop -Root $root -Baseline $baseline -StartToken $tok -WaitResult $w
$report.InitialStopProof = $proof
if (-not $proof.Ok) { Finish 33 'first_stop_not_confirmed' $proof.Reason }
$s3 = $proof.Status
$report.BootId = $s3.BootId

# 4. preset
$failed = $false
foreach ($c in $cmds) {
    $current = Get-KdStatus $root
    if (-not (Test-KdPrepSameSession $baseline $current) -or $current.EffectiveState -ne 'break') {
        Finish 34 'session_left_initial_stop' 'session identity or confirmed break changed before preset command'
    }
    $r = Invoke-KdSend -KdDir $root -Command $c -TimeoutSeconds 30
    $row = [ordered]@{ Command = $c; Result = $(if ($r.ExitCode -eq 0 -and $r.Consumed -and $r.Ack -and $r.BootId -eq $baseline.BootId) { 'accepted' } else { 'REJECTED:' + $r.State }); ExitCode = $r.ExitCode; Errors = $r.Errors }
    $report.Lines += , $row
    if ($r.ExitCode -eq 0 -and $r.Consumed -and $r.Ack -and $r.BootId -eq $baseline.BootId) { $report.Accepted++ } else { $report.Rejected++; $failed = $true; if (-not $ContinueOnError) { break } }
}
if ($failed -and -not $ContinueOnError) { Finish 34 'preset_line_failed' 'a preset line failed: g NOT sent, target stays in break (send g by hand after review)' }
$current = Get-KdStatus $root
if (-not (Test-KdPrepSameSession $baseline $current) -or $current.EffectiveState -ne 'break') {
    Finish 34 'session_left_initial_stop' 'session identity or confirmed break changed before bl'
}
$bl = Invoke-KdSend -KdDir $root -Command 'bl' -TimeoutSeconds 30
$report.Breakpoints = $bl.Output
if ($bl.ExitCode -ne 0 -or -not $bl.Consumed -or -not $bl.Ack -or $bl.BootId -ne $baseline.BootId) {
    Finish 34 'breakpoint_list_unconfirmed' 'bl did not acknowledge in the initial session; g NOT sent'
}
$current = Get-KdStatus $root
if (-not (Test-KdPrepSameSession $baseline $current) -or $current.EffectiveState -ne 'break') {
    Finish 34 'session_left_initial_stop' 'session identity or confirmed break changed after preset'
}
if ($failed -and -not $ContinueOnError) { Finish 34 'preset_line_failed' 'a preset line failed: g NOT sent, target stays in break (send g by hand after review)' }

# 5. g as a separate step
if ($NoGo) { Finish 0 'ready_no_go' 'preset applied, -NoGo: target left in break (send g: kd-send -Continue)' }
$g = Invoke-KdSend -KdDir $root -Continue -TimeoutSeconds 30
$report.Go = [ordered]@{ ExitCode = $g.ExitCode; State = $g.State; TargetState = $g.TargetState }
if ($g.ExitCode -ne 3) { Finish 36 'go_failed' "g failed: $($g.State) $($g.Message)" }
Finish 0 'go_sent' 'preset applied and g sent as a separate request'



