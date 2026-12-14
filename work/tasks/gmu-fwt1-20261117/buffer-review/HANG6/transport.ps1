# Local transport adapter. No target command is generated here except the supplied allowlisted read.
[CmdletBinding()]
param([string]$KdDir,[int]$ExpectedBoot,[string]$Command='', [int]$TimeoutSeconds=3)
$ErrorActionPreference='Stop'
$repo=Split-Path (Split-Path (Split-Path (Split-Path (Split-Path $PSScriptRoot))))
$lib=Join-Path $repo 'tools/kd-v3/kdv3-lib.ps1'
. $lib
function Emit($v) { ConvertTo-Json -InputObject $v -Depth 12 -Compress }
try {
    $st=Get-KdStatus -Root $KdDir
    if ($st.Verdict -ne 'ok' -or -not $st.Alive -or $st.EffectiveState -ne 'break' -or $st.BootId -ne $ExpectedBoot) {
        Emit @{AdapterStatus='hold';Status=$st;Message='not confirmed stopped in expected boot'}; exit 2
    }
    if (-not $Command) { Emit @{AdapterStatus='ok';Status=$st}; exit 0 }
    if ($Command -notmatch '^(r pc; r x20; r w21; r w22|r pc; r x21; r \$t18|!pfn [0-9a-f]+|!dq \[(c|uc|wc)\] [0-9a-f]+ L200)$') { throw 'read command outside allowlist' }
    $json=& (Join-Path $repo 'tools/kd-v3/kd-send.ps1') -KdDir $KdDir -Command $Command -TimeoutSeconds $TimeoutSeconds -LockWaitSeconds 1
    $rc=$LASTEXITCODE
    $r=($json -join "`n") | ConvertFrom-Json
    $envelope=[ordered]@{AdapterStatus='hold';SenderExit=$rc;Sender=$r;Status=$st;FullOutput=$null}
    if ($rc -ne 0 -or $r.ExitCode -ne 0 -or $r.State -ne 'acknowledged' -or $r.BootId -ne $ExpectedBoot -or $r.TargetState -ne 'break' -or -not $r.Consumed -or -not $r.Ack) { Emit $envelope; exit 2 }
    # Sender's Output is capped at 8000 chars. Recover only the acknowledged byte interval,
    # never an unbounded tail or an old rotated log.
    if ($r.LogPos -notmatch '^(\d+):(\d+):(\d+)$') { throw 'missing start token' }
    $gen=[long]$Matches[1];$lo=[long]$Matches[2];$ct=[long]$Matches[3]
    if ($r.LogPosEnd -notmatch '^(\d+):(\d+):(\d+)$') { throw 'missing end token' }
    $hi=[long]$Matches[2]
    if ([long]$Matches[1] -ne $gen -or [long]$Matches[3] -ne $ct -or $hi -le $lo -or ($hi-$lo) -gt 65536) { throw 'rotated/oversize log interval' }
    if ((Get-KdLogGen $KdDir) -ne $gen -or (Get-KdLogCtime $KdDir) -ne $ct) { throw 'log epoch changed' }
    $fs=[IO.File]::Open((Join-Path $KdDir 'out.log'),[IO.FileMode]::Open,[IO.FileAccess]::Read,([IO.FileShare]::ReadWrite -bor [IO.FileShare]::Delete))
    try {
        [void]$fs.Seek($lo,[IO.SeekOrigin]::Begin);$buf=New-Object byte[] ([int]($hi-$lo));$n=0
        while ($n -lt $buf.Length) { $got=$fs.Read($buf,$n,$buf.Length-$n); if ($got -eq 0) { throw 'short log interval' }; $n+=$got }
    } finally { $fs.Dispose() }
    if ((Get-KdLogGen $KdDir) -ne $gen -or (Get-KdLogCtime $KdDir) -ne $ct) { throw 'log epoch changed during read' }
    $full=[Text.Encoding]::UTF8.GetString($buf)
    $ackrx='(?m)^\s*(?:(?:\d+:\s*)?kd>\s*)*'+[regex]::Escape([string]$r.Ack)+'\s*$'
    if ([regex]::Matches($full,$ackrx).Count -ne 1) { throw 'ACK missing/ambiguous in raw interval' }
    $after=Get-KdStatus -Root $KdDir
    if ($after.Verdict -ne 'ok' -or $after.EffectiveState -ne 'break' -or $after.BootId -ne $ExpectedBoot) { throw 'target epoch changed after read' }
    $envelope.AdapterStatus='ok';$envelope.FullOutput=$full;$envelope.Status=$after;Emit $envelope;exit 0
} catch { Emit @{AdapterStatus='hold';Message=$_.Exception.Message};exit 2 }
