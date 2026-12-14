# kd-status.ps1 v3: honest status. Checks wrapper PID liveness (with start time) and heartbeat freshness.
# Exit: 0 wrapper alive and fresh, 4 wrapper dead, 5 status stale, 6 no status file. -Json prints machine form.
# ASCII-only file.
[CmdletBinding(PositionalBinding = $false)]
param([string]$KdDir = '', [int]$TailLines = 8, [switch]$Json, [int]$StaleSeconds = 10)
. (Join-Path $PSScriptRoot 'kdv3-lib.ps1')
$root = Resolve-KdRoot $KdDir
$s = Get-KdStatus -Root $root -StaleSeconds $StaleSeconds
$code = 0
switch ($s.Verdict) { 'wrapper_dead' { $code = 4 } 'status_stale' { $code = 5 } 'no_status' { $code = 6 } }
if ($Json) {
    $o = [ordered]@{ Verdict = $s.Verdict; Alive = $s.Alive; EffectiveState = $s.EffectiveState; State = $s.State; BootId = $s.BootId; WrapperPid = $s.WrapperPid; KdPid = $s.KdPid
        HeartbeatAgeSeconds = $s.HeartbeatAgeSeconds; BreakSeconds = $s.BreakSeconds; FrozenWarn = $s.FrozenWarn; FatalCollected = $s.FatalCollected; FatalFile = $s.FatalFile; Message = $s.Message }
    ConvertTo-Json -InputObject $o -Depth 4
    exit $code
}
Write-Host "kd root: $root"
if ($s.Verdict -ne 'ok') {
    Write-Host ("WRAPPER NOT TRUSTED: " + $s.Verdict.ToUpper() + " - " + $s.Message) -ForegroundColor Red
    Write-Host ("effective state: " + $s.EffectiveState + "  (do NOT rely on the State field in status.json)")
} else {
    Write-Host ("wrapper alive pid=$($s.WrapperPid) heartbeat $($s.HeartbeatAgeSeconds)s ago; kd pid=$($s.KdPid) alive=$($s.KdAlive); state=$($s.State); boot=$($s.BootId)")
    if ($s.State -eq 'break') {
        Write-Host ("target in break for $($s.BreakSeconds) s") -ForegroundColor $(if ($s.FrozenWarn) { 'Yellow' } else { 'Gray' })
        if ($s.FrozenWarn) { Write-Host 'WARNING: target is FROZEN in break (SSH/network down). Send g: kd-send -Mode ContinueIfBroken' -ForegroundColor Yellow }
    }
    if ($s.State -eq 'target_fatal') { Write-Host ("FATAL: first data collected=$($s.FatalCollected) file=$($s.FatalFile)") -ForegroundColor Red }
}
$lp = Join-Path $root 'out.log'
if (Test-Path -LiteralPath $lp) { Write-Host "--- out.log tail ($TailLines) ---"; Get-Content -LiteralPath $lp -Tail $TailLines }
exit $code
