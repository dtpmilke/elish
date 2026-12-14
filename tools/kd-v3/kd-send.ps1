# kd-send.ps1 v3 sender. NAMED PARAMETERS ONLY (positional binding is off).
#   kd-send.ps1 -Command 'r pc'                         run in break and STAY in break (v2 behaviour; status shows how long)
#   kd-send.ps1 -Command 'r pc' -Mode ContinueAfter     run, then g as a separate request
#   kd-send.ps1 -Mode ContinueIfBroken                  guarded g: sent only if the target stands in break
#   kd-send.ps1 -Continue                               g (exactly), exit 3 = dispatched (v2 compatible)
# Exit codes: see kdv3-lib.ps1 (0 ok, 1 rejected, 2 timeout, 3 g dispatched, 4 wrapper dead, 5 running, 6 not ready,
#             7 fatal collecting, 8 kd command error, 9 boot changed, 10 not consumed, 11 pending, 12 blocked, 13 queue, 14 wait).
# ASCII-only file.
[CmdletBinding(PositionalBinding = $false)]
param(
    [string]$Command = '',
    [string]$CommandFile = '',
    [switch]$Continue,
    [switch]$AllowContinue,
    [ValidateSet('Stay', 'ContinueAfter', 'ContinueIfBroken')][string]$Mode = 'Stay',
    [string]$KdDir = '',
    [ValidateRange(1, 3600)][int]$TimeoutSeconds = 30,
    [int]$LockWaitSeconds = 60,
    [switch]$Force,
    [switch]$NoNormalize,
    [switch]$AllowDanger,
    [switch]$ClearBlock,
    [string]$WaitFor = '',
    [int]$WaitTimeoutSeconds = 30
)
. (Join-Path $PSScriptRoot 'kdv3-lib.ps1')
try {
    if ($CommandFile) {
        # command-from-file mode: every non-empty, non-# line is ONE request, sent exactly as written (no shell quoting involved)
        if (-not (Test-Path -LiteralPath $CommandFile -PathType Leaf)) { [Console]::Error.WriteLine("kd-send: command file not found: $CommandFile"); exit 1 }
        $all = @(); $worst = 0
        foreach ($raw in [IO.File]::ReadAllLines($CommandFile, (New-Object Text.UTF8Encoding($false)))) {
            $l = $raw.TrimEnd("`r", "`n")
            if (-not $l.Trim() -or $l.TrimStart().StartsWith('#')) { continue }
            $one = Invoke-KdSend -KdDir $KdDir -Command $l -Mode $Mode -Force:$Force -NoNormalize:$NoNormalize -AllowDanger:$AllowDanger -ClearBlock:$ClearBlock -TimeoutSeconds $TimeoutSeconds -LockWaitSeconds $LockWaitSeconds
            $all += , $one
            if ([int]$one.ExitCode -ne 0) { $worst = [int]$one.ExitCode; break }
        }
        ConvertTo-Json -InputObject @($all) -Depth 8
        exit $worst
    }
    if ($AllowContinue -and $Command -and $Command.Trim() -ceq 'g') { $Continue = [switch]$true }   # v2 spelling: -Command g -AllowContinue
    if (-not $Continue -and $Mode -ne 'ContinueIfBroken' -and -not $Command) { [Console]::Error.WriteLine('kd-send: -Command, -Continue or -Mode ContinueIfBroken is required'); exit 1 }
    $res = Invoke-KdSend -KdDir $KdDir -Command $Command -Mode $Mode -Continue:$Continue -Force:$Force -NoNormalize:$NoNormalize -AllowDanger:$AllowDanger -ClearBlock:$ClearBlock `
        -TimeoutSeconds $TimeoutSeconds -LockWaitSeconds $LockWaitSeconds -WaitFor $WaitFor -WaitTimeoutSeconds $WaitTimeoutSeconds
    ConvertTo-Json -InputObject $res -Depth 8
    foreach ($w in @($res.Warnings)) { if ($w -match 'HELD IN BREAK') { [Console]::Error.WriteLine("WARNING: $w") } }
    exit ([int]$res.ExitCode)
} catch {
    [Console]::Error.WriteLine($_.Exception.Message)
    exit 1
}
