# One pinned r6 request; input is data written to an exclusive journal.
param([Parameter(Mandatory=$true)][string]$Config)
$ErrorActionPreference = 'Stop'
$c = Get-Content -LiteralPath $Config -Raw | ConvertFrom-Json
. $c.library
$q = Enter-KdSendQueue -Root $c.kd_dir -WaitSeconds 0
if (-not $q.Ok) { throw 'KD queue unavailable' }
try {
    $s = Get-KdStatus -Root $c.kd_dir
    if ($s.Verdict -ne 'ok' -or -not $s.Alive -or -not $s.KdAlive -or
        $s.EffectiveState -ne 'break' -or $s.BootId -ne $c.boot_id -or
        $s.WrapperPid -ne $c.wrapper_pid -or $s.KdPid -ne $c.kd_pid -or
        $s.Raw.WrapperStartTicks -ne $c.wrapper_start_ticks -or
        (Get-KdProcStartTicks $c.kd_pid) -ne $c.kd_start_ticks -or
        $s.Raw.KernelBase -cne $c.kernel_base -or
        $s.Raw.BreakSinceUtc -cne $c.break_since -or
        (Get-KdLogPos $c.kd_dir) -cne $c.cursor) { throw 'stop, cursor or process identity changed in queue' }
    foreach ($name in @('in.txt','break','blocked-request.json')) {
        if (Test-Path -LiteralPath (Join-Path $c.kd_dir $name)) { throw 'pending harness request' }
    }
    if ($c.kind -eq 'continue') {
        if ($c.command -cne 'g') { throw 'expected separate continue' }
    } elseif ($c.kind -eq 'ordinary') {
        $v = Test-KdCommandLine -Line $c.command
        if (-not $v.Ok -or $v.Command -cne $c.command) { throw 'invalid KD request' }
    } else { throw 'unknown KD request kind' }
    $result = Send-KdOne -Root $c.kd_dir -Kind $c.kind -Command $c.command -TimeoutSeconds $c.seconds
    $result | ConvertTo-Json -Depth 14 -Compress
    if ($c.kind -eq 'continue' -and $result.ExitCode -eq 3) { exit 0 }
    exit ([int]$result.ExitCode)
} finally { Exit-KdSendQueue $q }
