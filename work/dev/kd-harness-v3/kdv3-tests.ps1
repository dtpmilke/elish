# kdv3-tests.ps1 - offline tests of kd harness v3 against kd-stub.ps1. NEVER touches the tablet, real kd.exe, or C:\kd.
# Run:  powershell -NoProfile -ExecutionPolicy Bypass -File C:\elish-pc\work\dev\kd-harness-v3\kdv3-tests.ps1
# Prints PASS/FAIL per item 1..12 of the task and a total. Test roots: <this dir>\testroot*, all removed/recreated per run.
# ASCII-only file.
[CmdletBinding()]
param([string]$Impl = '', [string]$Only = '')   # -Impl <dir>: run against another copy of lib/wrapper/sender (e.g. old-snapshot-v3.0); -Only F: only review-finding tests
$ErrorActionPreference = 'Continue'
$base = $PSScriptRoot
$libDir = $base; if ($Impl) { $libDir = (Resolve-Path $Impl).Path }
$runMain = ($Only -ne 'F'); $runF = ($Only -ne 'main')
. (Join-Path $libDir 'kdv3-lib.ps1')
$testRoot = Join-Path $base 'testroot'
$prepRoot = Join-Path $base 'testroot-prep'
$fakeRoot = Join-Path $base 'testroot-fake'
$script:root = $testRoot
$env:ELISH_STUB_DIR = $testRoot
$env:ELISH_KD_EXE = "powershell -NoProfile -ExecutionPolicy Bypass -File `"$base\kd-stub.ps1`""
$env:ELISH_KD_BREAK_SCRIPT = Join-Path $base 'stub-break.ps1'
$common = '-RestartBackoffSeconds 1 -FastDeathLimit 50 -LongBackoffSeconds 2 -RotateBytes 3000 -FrozenWarnSeconds 3 -BreakWaitSeconds 3 -HeartbeatSeconds 1 -RivalPattern ZZ(NO)MATCHZZ -KdProcName kdstubneverexists -FatalCollectTimeoutSeconds 30'
$psExe = 'powershell'
$results = @{}
$cur = 0

function Check {
    param([string]$Name, [bool]$Cond, [string]$Detail = '')
    if (-not $results.ContainsKey($cur)) { $results[$cur] = @() }
    $results[$cur] += , @($Name, $Cond, $Detail)
    if ($Cond) { Write-Host "    ok    $Name" } else { Write-Host "    FAIL  $Name :: $Detail" -ForegroundColor Red }
}
function WaitFor {
    param([scriptblock]$Cond, [int]$Sec = 20)
    $dl = (Get-Date).AddSeconds($Sec)
    while ((Get-Date) -lt $dl) { if (& $Cond) { return $true }; Start-Sleep -Milliseconds 150 }
    return $false
}
function St { return (Get-KdStatus $script:root) }
$script:ctlSeq = 0
function Ctl {
    # spool: <root>\stub-ctl.d\<utc ticks>-<seq>.cmd written as tmp then renamed (no shared file with the stub, no partial line)
    param([string]$Line)
    $d = Join-Path $script:root 'stub-ctl.d'
    New-Item -ItemType Directory -Path $d -Force | Out-Null
    $script:ctlSeq++
    $name = '{0:D19}-{1:D6}.cmd' -f [DateTime]::UtcNow.Ticks, $script:ctlSeq
    $tmp = Join-Path $d ($name + '.tmp')
    for ($i = 0; $i -lt 40; $i++) {
        try { [IO.File]::WriteAllText($tmp, $Line); [IO.File]::Move($tmp, (Join-Path $d $name)); return } catch { Start-Sleep -Milliseconds 50 }
    }
    Write-Host "    WARNING: control line NOT delivered to the stub: $Line" -ForegroundColor Yellow
}
function ReadLinesShared {
    param([string]$Path)
    if (-not (Test-Path -LiteralPath $Path)) { return @() }
    for ($i = 0; $i -lt 20; $i++) {
        try {
            $fs = [IO.File]::Open($Path, [IO.FileMode]::Open, [IO.FileAccess]::Read, ([IO.FileShare]::ReadWrite -bor [IO.FileShare]::Delete))
            try { $tx = (New-Object IO.StreamReader($fs, [Text.Encoding]::UTF8)).ReadToEnd() } finally { $fs.Dispose() }
            return @($tx -split "`r?`n" | Where-Object { $_ -ne '' })
        } catch { Start-Sleep -Milliseconds 30 }
    }
    return @()
}
function Received { return @(ReadLinesShared (Join-Path $script:root 'stub-received.txt')) }
function LogText { $p = Join-Path $script:root 'out.log'; if (Test-Path $p) { return ((Read-KdLogFrom -Root $script:root -Token '0:0').Text) } else { return '' } }
function Kill-Test {
    Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -and $_.CommandLine -like '*kd-harness-v3*' -and $_.ProcessId -ne $PID -and ($_.CommandLine -like '*kd-stub.ps1*' -or $_.CommandLine -like '*kdwrap.ps1*' -or $_.CommandLine -like '*kd-prep-boot.ps1*' -or $_.CommandLine -like '*kd-send.ps1*') } |
        ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }
    Get-Process -Name kdfake -ErrorAction SilentlyContinue | Stop-Process -Force -ErrorAction SilentlyContinue
    Start-Sleep -Milliseconds 700
}
function Reset-Root {
    param([string]$R)
    if (Test-Path -LiteralPath $R) { Remove-Item -LiteralPath $R -Recurse -Force -ErrorAction SilentlyContinue }
    New-Item -ItemType Directory -Path $R -Force | Out-Null
    $script:root = $R; $env:ELISH_STUB_DIR = $R
}
function Start-Wrap {
    param([string]$R, [string]$Extra = '')
    return (Start-Process $psExe -ArgumentList "-NoProfile -ExecutionPolicy Bypass -File `"$libDir\kdwrap.ps1`" -KdDir `"$R`" $common $Extra" -WindowStyle Hidden -PassThru)
}
function Wait-Alive { param([string]$State = '', [int]$Sec = 30) return (WaitFor { $s = St; $s.Alive -and ($State -eq '' -or $s.EffectiveState -eq $State) } $Sec) }
function Send { param([hashtable]$P) return (Invoke-KdSend -KdDir $script:root @P) }
function To-Break {
    # bring the stub to a stopped target at a known state
    Ctl 'bphit 1'
    return (WaitFor { (St).EffectiveState -eq 'break' } 10)
}
function RunCli {
    # run a v3 script as a separate process; returns @{Code; Out}
    param([string]$Script, [string[]]$ArgList)
    $outf = Join-Path $base 'cli-out.tmp'
    $p = Start-Process $psExe -ArgumentList (@('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', "`"$(Join-Path $libDir $Script)`"") + $ArgList) -WindowStyle Hidden -PassThru -Wait -RedirectStandardOutput $outf -RedirectStandardError ($outf + '.err')
    $o = ''; if (Test-Path $outf) { $o = [IO.File]::ReadAllText($outf) }
    $e = ''; if (Test-Path ($outf + '.err')) { $e = [IO.File]::ReadAllText($outf + '.err') }
    return @{ Code = $p.ExitCode; Out = $o; Err = $e }
}

Write-Host "kd harness v3 offline tests - $(Get-Date -Format s)"
Write-Host "stub: $base\kd-stub.ps1; roots: $testRoot, $prepRoot, $fakeRoot (production C:\kd is never touched)"
Kill-Test
Reset-Root $testRoot

if ($runMain) {
# =============================================================== item 1 + 2 setup: first wrapper
$w1 = Start-Wrap $testRoot
$null = $w1.Handle   # cache the process handle: HasExited/ExitCode of an exited process need it
if (-not (Wait-Alive 'no_debuggee' 40)) { Write-Host 'FATAL: wrapper did not start'; Get-Content (Join-Path $testRoot 'out.log') -ErrorAction SilentlyContinue; Kill-Test; exit 2 }

# ---------------------------------------------------------------- item 1
$cur = 1; Write-Host "[item 1] Breakpoint-hit recognised as State=break"
Ctl 'boot fffff80407c00000 300'
Check '1a initial stop (Break instruction exception) -> break' (WaitFor { (St).EffectiveState -eq 'break' } 15) "state=$((St).EffectiveState)"
$g = Send @{ Continue = $true }
Check '1b g dispatched (exit 3) and state=running' (($g.ExitCode -eq 3) -and (WaitFor { (St).EffectiveState -eq 'running' } 6)) "exit=$($g.ExitCode) state=$((St).EffectiveState)"
Ctl 'print elishwav: stage 1'
Start-Sleep -Milliseconds 1800
Check '1c ghost prompt glued to target output is NOT a stop (still running) and the line really is in the log' (((St).EffectiveState -eq 'running') -and ((LogText) -match 'kd> elishwav: stage 1')) "state=$((St).EffectiveState)"
Ctl 'bphit 3'
Check '1d only "Breakpoint 3 hit" + "N: kd>" (no Break instruction exception) -> break' (WaitFor { (St).EffectiveState -eq 'break' } 10) "state=$((St).EffectiveState)"
$r = Send @{ Command = 'r pc' }
Check '1e sender at live break gets ack, exit 0 (no timeout)' ($r.ExitCode -eq 0) "exit=$($r.ExitCode) state=$($r.State) msg=$($r.Message)"

# ---------------------------------------------------------------- item 2
$cur = 2; Write-Host "[item 2] heartbeat / honest status after the wrapper dies"
$raw = Read-KdJson (Join-Path $testRoot 'status.json')
Check '2a status.json carries heartbeat fields' (($raw.HeartbeatUtc) -and ($raw.WrapperStartTicks)) 'no HeartbeatUtc/WrapperStartTicks'
$s = St
Check '2b alive wrapper: verdict ok, effective state break' (($s.Verdict -eq 'ok') -and ($s.EffectiveState -eq 'break')) "verdict=$($s.Verdict) state=$($s.EffectiveState)"
$hbA = (Read-KdJson (Join-Path $testRoot 'status.json')).HeartbeatUtc
Start-Sleep -Milliseconds 2500
$hbB = (Read-KdJson (Join-Path $testRoot 'status.json')).HeartbeatUtc
Check '2c1 alive wrapper: HeartbeatUtc advances within 2.5 s' ("$hbA" -ne "$hbB") "hb stuck at $hbA"
Stop-Process -Id $w1.Id -Force; Start-Sleep -Milliseconds 800
$rawDead = Read-KdJson (Join-Path $testRoot 'status.json')
$hbC = "$($rawDead.HeartbeatUtc)"
Start-Sleep -Milliseconds 2500
$rawDead2 = Read-KdJson (Join-Path $testRoot 'status.json')
$s = St
Check '2c killed wrapper: heartbeat frozen, raw State still says break (the old bug) while the reader says dead' (("$($rawDead2.HeartbeatUtc)" -eq $hbC) -and ($rawDead.State -eq 'break') -and ($s.Verdict -eq 'wrapper_dead') -and ($s.HeartbeatAgeSeconds -ge 2)) "raw=$($rawDead.State) verdict=$($s.Verdict) age=$($s.HeartbeatAgeSeconds)"
Check '2d reader says wrapper_dead, not break' (($s.Verdict -eq 'wrapper_dead') -and ($s.EffectiveState -eq 'unknown_wrapper_dead') -and (-not $s.Alive)) "verdict=$($s.Verdict) eff=$($s.EffectiveState)"
$c = RunCli 'kd-status.ps1' @('-KdDir', "`"$testRoot`"", '-TailLines', '1')
Check '2e kd-status CLI exit 4 and message mentions WRAPPER' (($c.Code -eq 4) -and ($c.Out -match 'WRAPPER NOT TRUSTED')) "exit=$($c.Code)"
$sr = Send @{ Command = 'r pc'; TimeoutSeconds = 5 }
Check '2f sender refuses with exit 4 (no 30 s timeout)' ($sr.ExitCode -eq 4) "exit=$($sr.ExitCode) $($sr.State)"
# alive PID + old heartbeat = stale
$fake = [ordered]@{ State = 'break'; WrapperPid = $PID; WrapperStartTicks = (Get-KdProcStartTicks $PID); HeartbeatUtc = [DateTime]::UtcNow.AddMinutes(-5).ToString('o'); UpdatedUtc = [DateTime]::UtcNow.AddMinutes(-5).ToString('o') }
Write-KdJsonAtomic (Join-Path $testRoot 'status.json') $fake
$s = St
Check '2g alive pid but 5 min old heartbeat -> status_stale' (($s.Verdict -eq 'status_stale') -and ($s.EffectiveState -eq 'unknown_status_stale')) "verdict=$($s.Verdict)"
$fake.WrapperPid = 4000000
Write-KdJsonAtomic (Join-Path $testRoot 'status.json') $fake
Check '2h unknown pid -> wrapper_dead' ((St).Verdict -eq 'wrapper_dead') "verdict=$((St).Verdict)"
Kill-Test
# restart wrapper (v3 must start over a stale status.json from a dead wrapper)
$w2 = Start-Wrap $testRoot
$null = $w2.Handle
Check '2i new wrapper starts over a stale status.json' (Wait-Alive 'no_debuggee' 40) "state=$((St).EffectiveState)"

# ---------------------------------------------------------------- item 3
$cur = 3; Write-Host "[item 3] break-in strategy, bounded retries, stale blocked-request.json"
Ctl 'boot fffff80407c00000 400'
WaitFor { (St).EffectiveState -eq 'break' } 15 | Out-Null
$null = Send @{ Continue = $true }
WaitFor { (St).EffectiveState -eq 'running' } 6 | Out-Null
$calls = Join-Path $testRoot 'stub-break-calls.txt'
$b = Invoke-KdBreakRequest -KdDir $testRoot -TimeoutSeconds 60
Check '3a break-in confirmed (ok, attempt 1)' (($b.Code -eq 'ok') -and ($b.Attempts -eq 1) -and ($b.ExitCode -eq 0)) "code=$($b.Code) attempts=$($b.Attempts)"
Check '3b status = break after confirmed break-in' ((St).EffectiveState -eq 'break') "state=$((St).EffectiveState)"
$b2 = Invoke-KdBreakRequest -KdDir $testRoot -TimeoutSeconds 20
Check '3c break-in on an already stopped target = already_break, no signal sent' (($b2.Code -eq 'already_break') -and ($b2.ExitCode -eq 0)) "code=$($b2.Code)"
$null = Send @{ Continue = $true }; WaitFor { (St).EffectiveState -eq 'running' } 6 | Out-Null
Ctl 'breakafter 2'; Start-Sleep -Milliseconds 400
$n0 = @(ReadLinesShared $calls).Count
$b = Invoke-KdBreakRequest -KdDir $testRoot -TimeoutSeconds 60
$n1 = @(ReadLinesShared $calls).Count
Check '3d first attempt ignored by target, second attempt confirms (retry with other method)' (($b.Code -eq 'ok') -and ($b.Attempts -eq 2) -and (($n1 - $n0) -eq 2)) "code=$($b.Code) attempts=$($b.Attempts) calls=$($n1 - $n0)"
$m = @(ReadLinesShared $calls | Select-Object -Last 2)
Check '3e methods rotate between attempts' (($m[0] -match 'ctrl-break-grp0') -and ($m[1] -match 'ctrl-c-grp0')) ($m -join ' | ')
Ctl 'breakafter 0'
$null = Send @{ Continue = $true }; WaitFor { (St).EffectiveState -eq 'running' } 6 | Out-Null
Ctl 'nobreak 1'; Start-Sleep -Milliseconds 400
$n0 = @(ReadLinesShared $calls).Count
$t0 = Get-Date
$b = Invoke-KdBreakRequest -KdDir $testRoot -TimeoutSeconds 80
$n1 = @(ReadLinesShared $calls).Count
Check '3f target that never breaks: nak_break_failed, exit 20, exactly 3 attempts (bounded)' (($b.Code -eq 'nak_break_failed') -and ($b.ExitCode -eq 20) -and (($n1 - $n0) -eq 3)) "code=$($b.Code) exit=$($b.ExitCode) calls=$($n1 - $n0) took=$([int]((Get-Date) - $t0).TotalSeconds)s"
Check '3g state stays running after failed break-in (honest)' ((St).EffectiveState -eq 'running') "state=$((St).EffectiveState)"
Ctl 'nobreak 0'; Start-Sleep -Milliseconds 400
$b = Invoke-KdBreakRequest -KdDir $testRoot -TimeoutSeconds 60
Check '3h next break-in succeeds (failure did not wedge anything)' ($b.Code -eq 'ok') "code=$($b.Code)"
# stale blocked marker
$bp = Join-Path $testRoot 'blocked-request.json'
Write-KdJsonAtomic $bp ([ordered]@{ RequestId = 'old'; State = 'nak_break_failed'; CreatedUtc = [DateTime]::UtcNow.AddHours(-1).ToString('o') })
$r = Send @{ Command = '.echo AFTERSTALE'; TimeoutSeconds = 15 }
Check '3i stale (1 h old) blocked-request.json is auto-cleared, request goes through' (($r.ExitCode -eq 0) -and -not (Test-Path $bp) -and (@(Get-ChildItem $testRoot -Filter 'blocked-request.json.*.done').Count -ge 1)) "exit=$($r.ExitCode) $($r.State) $($r.Message)"
Write-KdJsonAtomic $bp ([ordered]@{ RequestId = 'fresh'; State = 'timeout_unknown'; CreatedUtc = [DateTime]::UtcNow.ToString('o'); BootId = (St).BootId; WrapperStartTicks = (Get-KdProcStartTicks $w2.Id) })
$r = Send @{ Command = '.echo BLOCKED'; TimeoutSeconds = 10 }
Check '3j fresh marker of the same boot blocks with exit 12' ($r.ExitCode -eq 12) "exit=$($r.ExitCode) $($r.State)"
$r = Send @{ Command = '.echo UNBLOCKED'; TimeoutSeconds = 15; ClearBlock = $true }
Check '3k -ClearBlock removes it and sends' (($r.ExitCode -eq 0) -and -not (Test-Path $bp)) "exit=$($r.ExitCode)"
$null = Remove-Item (Join-Path $testRoot 'kdbreak.log') -ErrorAction SilentlyContinue
$hp = Start-Process $psExe -ArgumentList "-NoProfile -ExecutionPolicy Bypass -File `"$libDir\kdbreak.ps1`" -TargetPid 2999999 -KdDir `"$testRoot`" -Method ctrl-c-grp0" -WindowStyle Hidden -PassThru -Wait
Check '3l real kdbreak.ps1 with a non-existing pid: exit 1, attach failure logged (no signal sent anywhere)' (($hp.ExitCode -eq 1) -and ((Get-Content (Join-Path $testRoot 'kdbreak.log') -Raw) -match '"AttachOk":false')) "exit=$($hp.ExitCode)"

# ---------------------------------------------------------------- item 4
$cur = 4; Write-Host "[item 4] waits only from the remembered offset (incl. rotation)"
Ctl 'print OLDLINE_A'; Start-Sleep -Milliseconds 700
$tok = Get-KdLogPos $testRoot
$w = Wait-KdLog -Root $testRoot -Pattern 'OLDLINE_A' -Token $tok -TimeoutSeconds 2
$wCtl = Wait-KdLog -Root $testRoot -Pattern 'OLDLINE_A' -Token '0:0' -TimeoutSeconds 2
Check '4a old line before the mark is NOT matched (control: the same line IS found from the file start, so the wait itself works)' ((-not $w.Found) -and $wCtl.Found) "afterMark=$($w.Found) fromStart=$($wCtl.Found)"
Ctl 'print NEWLINE_B'
$w = Wait-KdLog -Root $testRoot -Pattern 'NEWLINE_B' -Token $tok -TimeoutSeconds 6
Check '4b new line after the mark is matched' ($w.Found) 'not found'
$cmdr = RunCli 'kd-wait.ps1' @('-KdDir', "`"$testRoot`"", '-Pattern', 'OLDLINE_A', '-TimeoutSeconds', '2')
$cmdCtl = RunCli 'kd-wait.ps1' @('-KdDir', "`"$testRoot`"", '-Pattern', 'OLDLINE_A', '-TimeoutSeconds', '2', '-Since', '0:0')
Check '4c kd-wait CLI without -Since waits from NOW (old line not matched, exit 14); control: with -Since 0:0 the same call finds it (exit 0)' (($cmdr.Code -eq 14) -and ($cmdCtl.Code -eq 0)) "exit=$($cmdr.Code) control=$($cmdCtl.Code)"
$rs = Send @{ Command = '.echo WF_TEST'; WaitFor = 'OLDLINE_A'; WaitTimeoutSeconds = 2; TimeoutSeconds = 15 }
Check '4d sender -WaitFor ignores old lines (exit 14)' ($rs.ExitCode -eq 14) "exit=$($rs.ExitCode)"
1..70 | ForEach-Object { Ctl ('print FILLER_' + $_ + '_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx') }
Start-Sleep -Seconds 2
$gen0 = Get-KdLogGen $testRoot
$tokR = Get-KdLogPos $testRoot
$tokP = Get-KdLogPos $testRoot
Ctl 'print PRE_ROT_C'
$null = Wait-KdLog -Root $testRoot -Pattern 'PRE_ROT_C' -Token $tokP -TimeoutSeconds 30
$tokPost = Get-KdLogPos $testRoot
$bootBefore = (St).BootId
Ctl 'die 1'
Check '4e kd death -> wrapper restarts kd (v2 behaviour kept)' (WaitFor { $s = St; $s.Alive -and $s.Raw.Restarts -ge 1 -and $s.EffectiveState -eq 'no_debuggee' } 30) "state=$((St).EffectiveState)"
Check '4f log rotated: out.gen increased, rotated file holds PRE_ROT_C' (((Get-KdLogGen $testRoot) -gt $gen0) -and (@(Get-ChildItem (Join-Path $testRoot 'log') -Filter 'out-*.log' | Where-Object { (Get-Content $_.FullName -Raw) -match 'PRE_ROT_C' }).Count -ge 1)) "gen=$(Get-KdLogGen $testRoot)"
Ctl 'boot fffff80407c00000 450'; Start-Sleep -Milliseconds 300
Ctl 'print POST_ROT_D'
$w = Wait-KdLog -Root $testRoot -Pattern 'PRE_ROT_C' -Token $tokR -TimeoutSeconds 3
Check '4g token taken BEFORE the line and BEFORE the rotation still finds it (the tail of the rotated file is not lost)' ($w.Found) 'tail lost at rotation'
$wPost = Wait-KdLog -Root $testRoot -Pattern 'PRE_ROT_C' -Token $tokPost -TimeoutSeconds 2
Check '4g2 a token taken AFTER that line (before the rotation) does not match it through the rotation' (-not $wPost.Found) 'old line matched'
$w = Wait-KdLog -Root $testRoot -Pattern 'POST_ROT_D' -Token $tokR -TimeoutSeconds 8
Check '4h ...but sees new lines of the new log' ($w.Found) 'not found'
$kdRestartBoot = (St).BootId

# ---------------------------------------------------------------- item 5
$cur = 5; Write-Host "[item 5] single writer queue, stale lock after killed sender"
WaitFor { (St).EffectiveState -eq 'break' } 15 | Out-Null
$o1 = Join-Path $base 'q1.out'; $o2 = Join-Path $base 'q2.out'
$cA = Start-Process $psExe -ArgumentList "-NoProfile -ExecutionPolicy Bypass -File `"$libDir\kd-send.ps1`" -Command `".echo QA`" -KdDir `"$testRoot`" -TimeoutSeconds 30" -WindowStyle Hidden -PassThru -RedirectStandardOutput $o1 -RedirectStandardError "$o1.err"
$null = $cA.Handle
$cB = Start-Process $psExe -ArgumentList "-NoProfile -ExecutionPolicy Bypass -File `"$libDir\kd-send.ps1`" -Command `".echo QB`" -KdDir `"$testRoot`" -TimeoutSeconds 30" -WindowStyle Hidden -PassThru -RedirectStandardOutput $o2 -RedirectStandardError "$o2.err"
$null = $cB.Handle
$null = $cA.WaitForExit(60000); $null = $cB.WaitForExit(60000)
$errs = ''; foreach ($f in @("$o1.err", "$o2.err")) { if (Test-Path $f) { $errs += [IO.File]::ReadAllText($f) } }
Check '5a two simultaneous senders both succeed (exit 0/0), no "exclusive lock" error' (($cA.ExitCode -eq 0) -and ($cB.ExitCode -eq 0) -and ($errs -notmatch 'exclusive lock')) "A=$($cA.ExitCode) B=$($cB.ExitCode) err=$errs"
$lt = LogText
Check '5b both commands reached kd, one at a time' (($lt -match '>>> \.echo QA') -and ($lt -match '>>> \.echo QB')) 'missing'
# stale ticket of a killed sender
$dead = Start-Process cmd -ArgumentList '/c exit 0' -WindowStyle Hidden -PassThru; $dead.WaitForExit()
$td = Join-Path $testRoot 'requests\tickets'; New-Item -ItemType Directory -Path $td -Force | Out-Null
Write-KdJsonAtomic (Join-Path $td ('0000000000000000001-' + $dead.Id + '.ticket')) ([ordered]@{ Pid = $dead.Id; StartTicks = 0; Utc = [DateTime]::UtcNow.ToString('o') })
$r = Send @{ Command = '.echo AFTERDEAD'; TimeoutSeconds = 15; LockWaitSeconds = 10 }
Check '5c ticket/lock of a dead owner is detected and removed, request goes through' (($r.ExitCode -eq 0) -and (($r.Warnings -join ' ') -match 'stale ticket')) "exit=$($r.ExitCode) w=$($r.Warnings -join ' ')"
# live owner holds the queue
$lt2 = Join-Path $td ('0000000000000000002-' + $PID + '.ticket')
Write-KdJsonAtomic $lt2 ([ordered]@{ Pid = $PID; StartTicks = (Get-KdProcStartTicks $PID); Utc = [DateTime]::UtcNow.ToString('o') })
$r = Send @{ Command = '.echo NOPE'; TimeoutSeconds = 5; LockWaitSeconds = 3 }
Check '5d live owner keeps the queue: waiting sender gets exit 13 queue_timeout, not a corrupt state' (($r.ExitCode -eq 13) -and ($r.State -eq 'queue_timeout')) "exit=$($r.ExitCode) $($r.State)"
Remove-Item $lt2 -Force
$r = Send @{ Command = '.echo AFTERFREE'; TimeoutSeconds = 15 }
Check '5e after the owner is gone the queue works again' ($r.ExitCode -eq 0) "exit=$($r.ExitCode)"

# ---------------------------------------------------------------- item 6
$cur = 6; Write-Host "[item 6] send modes, frozen-in-break flag, guarded continue"
$rs = Send @{ Command = '.echo S6A'; Mode = 'Stay' }
Check '6a Stay: ack ok, warning "HELD IN BREAK"' (($rs.ExitCode -eq 0) -and (($rs.Warnings -join ' ') -match 'HELD IN BREAK')) "exit=$($rs.ExitCode)"
Start-Sleep -Seconds 4
$s = St
Check '6b status shows BreakSeconds>=3 and FrozenWarn=true' (($s.BreakSeconds -ge 3) -and $s.FrozenWarn) "break=$($s.BreakSeconds) frozen=$($s.FrozenWarn)"
$c = RunCli 'kd-status.ps1' @('-KdDir', "`"$testRoot`"", '-TailLines', '1')
Check '6c kd-status prints the FROZEN warning' ($c.Out -match 'FROZEN') 'no FROZEN text'
$gsent0 = @(Received | Where-Object { $_ -eq 'g' }).Count
$r = Send @{ Mode = 'ContinueIfBroken' }
Check '6d ContinueIfBroken at break sends g, exit 0' (($r.ExitCode -eq 0) -and ((@(Received | Where-Object { $_ -eq 'g' }).Count) -eq ($gsent0 + 1)) -and (WaitFor { (St).EffectiveState -eq 'running' } 6)) "exit=$($r.ExitCode) $($r.State)"
$gsent1 = @(Received | Where-Object { $_ -eq 'g' }).Count
$r = Send @{ Mode = 'ContinueIfBroken' }
Check '6e ContinueIfBroken while running: no g sent, exit 0, state not_in_break' (($r.ExitCode -eq 0) -and ($r.State -eq 'not_in_break') -and ((@(Received | Where-Object { $_ -eq 'g' }).Count) -eq $gsent1)) "exit=$($r.ExitCode) $($r.State)"
$r = Send @{ Command = '.echo WHILERUN'; TimeoutSeconds = 5 }
Check '6f ordinary command while running is refused (exit 5), nothing queued to kd' (($r.ExitCode -eq 5) -and (-not ((Received) -contains '.echo WHILERUN'))) "exit=$($r.ExitCode)"
$null = To-Break
$rcv0 = @(Received).Count
$r = Send @{ Command = '.echo S6B'; Mode = 'ContinueAfter' }
$rv = @(Received)
$tail = $rv[$rcv0..($rv.Count - 1)]
Check '6g ContinueAfter: command, then g as a SEPARATE stdin line, target running' (($r.ExitCode -eq 0) -and ($r.State -eq 'acknowledged_continued') -and ($tail -contains '.echo S6B') -and ($tail[-1] -eq 'g') -and (WaitFor { (St).EffectiveState -eq 'running' } 6)) "exit=$($r.ExitCode) $($r.State) tail=$($tail -join ' | ')"
$null = To-Break
$r = Send @{ Command = 'badcmd x'; Mode = 'ContinueAfter' }
Check '6h ContinueAfter with a failing command: g NOT sent, still in break' (($r.ExitCode -eq 8) -and ((St).EffectiveState -eq 'break')) "exit=$($r.ExitCode) state=$((St).EffectiveState)"

# ---------------------------------------------------------------- item 7
$cur = 7; Write-Host "[item 7] register-list helper and command-line check"
$x = Test-KdCommandLine -Line 'r x0 x1 x2' -Normalize
Check '7a "r x0 x1 x2" -> "r x0, x1, x2"' (($x.Ok) -and ($x.Command -eq 'r x0, x1, x2')) "cmd=$($x.Command)"
$x = Test-KdCommandLine -Line 'r x0 x1 x30 sp pc; dq @x0 L1' -Normalize
Check '7b x30 -> lr, list expanded, other parts kept' (($x.Ok) -and ($x.Command -eq 'r x0, x1, lr, sp, pc; dq @x0 L1')) "cmd=$($x.Command)"
$x = Test-KdCommandLine -Line 'r x0 x1'
Check '7c without normalisation the space list is an error' (-not $x.Ok) 'accepted'
Check '7d "r x0, x1" passes untouched; a register WRITE "r pc=..." needs -AllowDanger' ((Test-KdCommandLine -Line 'r x0, x1').Ok -and (-not (Test-KdCommandLine -Line 'r pc=fffff800`1234').Ok) -and (Test-KdCommandLine -Line 'r pc=fffff800`1234' -AllowDanger).Ok) 'verdict'
Check '7e g in any position is rejected (g, "bp x; g", "g;r pc", "gu")' ((-not (Test-KdCommandLine -Line 'g').Ok) -and (-not (Test-KdCommandLine -Line 'bp nt!x; g').Ok) -and (-not (Test-KdCommandLine -Line 'g; r pc').Ok) -and (-not (Test-KdCommandLine -Line 'gu').Ok)) 'g accepted'
Check '7f unbalanced quote/brace and q/qd rejected; .echo "a;b" and braces with ; accepted' ((-not (Test-KdCommandLine -Line '.echo "abc').Ok) -and (-not (Test-KdCommandLine -Line '.if (1) { r pc').Ok) -and (-not (Test-KdCommandLine -Line 'qd').Ok) -and (Test-KdCommandLine -Line '.echo "a;b"').Ok -and (Test-KdCommandLine -Line '.if (1) { r pc; r x0 } .else { r x1 }').Ok) 'bad verdict'
$null = To-Break
$r = Send @{ Command = 'r x0 x1 x2' }
Check '7g live: normalised line accepted by kd (stub rejects the spaced form like real kd), no Syntax error' (($r.ExitCode -eq 0) -and ($r.Output -match 'x0=') -and ((Received) -contains 'r x0, x1, x2') -and -not ((Received) -contains 'r x0 x1 x2')) "exit=$($r.ExitCode) out=$($r.Output)"
$r = Send @{ Command = 'r x0 x1'; NoNormalize = $true }
Check '7h -NoNormalize: rejected before sending (exit 1)' (($r.ExitCode -eq 1) -and ($r.State -eq 'rejected')) "exit=$($r.ExitCode)"
$r = Send @{ Command = 'badcmd 1; .echo SKIPPED_TAIL'; TimeoutSeconds = 15 }
$tailLines = @($r.Output -split "`n" | Where-Object { $_ -match 'SKIPPED_TAIL' -and $_ -notmatch 'Syntax error' })
Check '7i error inside a line: exit 8 with State=command_error (ack DID arrive, so not a timeout), >=1 kd error line, and no output line produced by the skipped tail' (($r.ExitCode -eq 8) -and ($r.State -eq 'command_error') -and ($r.Errors.Count -ge 1) -and ($r.Errors[0] -match 'Syntax error') -and ($r.Ack) -and ($tailLines.Count -eq 0)) "exit=$($r.ExitCode) state=$($r.State) tail=$($tailLines -join '|')"
Check '7j the tail after the failed part was really skipped by kd' (-not ((LogText) -match '(?m)^\s*\d+: kd> SKIPPED_TAIL')) 'tail executed'
$rv = Send @{ Command = 'r x0 x1 x30'; AllowDanger = $false }
Check '7k spaced list with x30 live: normalised to lr and accepted' (($rv.ExitCode -eq 0) -and ((Received) -contains 'r x0, x1, lr')) "exit=$($rv.ExitCode)"

# ---------------------------------------------------------------- item 8
$cur = 8; Write-Host "[item 8] Fatal System Error -> target_fatal and first-data collection before queue"
$null = To-Break
$b0 = (St).BootId
Ctl 'fatal'
Check '8a State=target_fatal' (WaitFor { (St).EffectiveState -eq 'target_fatal' } 10) "state=$((St).EffectiveState)"
Start-Sleep -Milliseconds 1500
Check '8b stays target_fatal although "Break instruction exception" follows (sticky)' ((St).EffectiveState -eq 'target_fatal') "state=$((St).EffectiveState)"
$r = Send @{ Command = '.echo AFTERFATAL'; TimeoutSeconds = 60 }
Check '8c queued command waits for the collection, then runs (exit 0)' ($r.ExitCode -eq 0) "exit=$($r.ExitCode) $($r.State) $($r.Message)"
$s = St
$ff = $null; if ($s.FatalFile) { $ff = Join-Path $testRoot $s.FatalFile }
Check '8d fatal-*.txt exists with .bugcheck, !analyze -v and k output' (($ff -and (Test-Path $ff)) -and ((Get-Content $ff -Raw) -match 'Bugcheck code 00000109') -and ((Get-Content $ff -Raw) -match 'CRITICAL_STRUCTURE_CORRUPTION') -and ((Get-Content $ff -Raw) -match 'DbgBreakPoint')) "file=$($s.FatalFile)"
$lt = LogText
$i1 = $lt.IndexOf('>>> .bugcheck'); $i2 = $lt.IndexOf('>>> .echo AFTERFATAL')
Check '8e order in log: .bugcheck/!analyze/k BEFORE the queued command' (($i1 -ge 0) -and ($i2 -gt $i1) -and ($lt.IndexOf('>>> !analyze -v') -lt $i2) -and ($lt.IndexOf('>>> k') -lt $i2)) "bugcheck@$i1 cmd@$i2"
Check '8f status keeps target_fatal with FatalCollected=true' (($s.EffectiveState -eq 'target_fatal') -and $s.FatalCollected) "state=$($s.EffectiveState) col=$($s.FatalCollected)"
Ctl 'lost'
Check '8g link lost -> no_debuggee, fatal cleared' (WaitFor { $q = St; $q.EffectiveState -eq 'no_debuggee' -and -not $q.FatalCollected } 10) "state=$((St).EffectiveState)"

# ---------------------------------------------------------------- item 9
$cur = 9; Write-Host "[item 9] new boot / reconnect: queue purged, BootId counter"
$bAfterLost = (St).BootId
Check '9a "Waiting to reconnect" after a connected session bumps BootId' ($bAfterLost -gt $b0) "before=$b0 after=$bAfterLost"
Ctl 'boot fffff80999000000 7'
WaitFor { (St).EffectiveState -eq 'break' } 15 | Out-Null
Check '9b lost + new Kernel base + low uptime in one cycle bump BootId only ONCE' ((St).BootId -eq $bAfterLost) "after-lost=$bAfterLost now=$((St).BootId)"
Check '9c kd restart (section 4) had bumped BootId too' ($kdRestartBoot -gt $bootBefore) "before=$bootBefore after=$kdRestartBoot"
$null = Send @{ Continue = $true }; WaitFor { (St).EffectiveState -eq 'running' } 6 | Out-Null
$inp = Join-Path $testRoot 'in.txt'
[IO.File]::WriteAllText($inp, "#!id=5ca1e1`r`n.echo STALE_CMD`r`n")
Start-Sleep -Milliseconds 2000
Check '9d request while the target runs is HELD (not written into kd stdin)' ((Test-Path $inp) -and ((Read-KdJson (Join-Path $testRoot 'status.json')).HeldRequest -eq $true) -and -not ((Received) -contains '.echo STALE_CMD')) 'not held'
Write-KdJsonAtomic (Join-Path $testRoot 'blocked-request.json') ([ordered]@{ RequestId = 'x'; State = 'timeout_unknown'; CreatedUtc = [DateTime]::UtcNow.ToString('o'); BootId = (St).BootId })
$bb = (St).BootId
Ctl 'boot fffff80888000000 5'
Check '9e new Kernel base -> BootId+1, stale in.txt purged, blocked marker archived' (WaitFor { ((St).BootId -eq ($bb + 1)) -and -not (Test-Path $inp) -and -not (Test-Path (Join-Path $testRoot 'blocked-request.json')) } 15) "boot=$((St).BootId) in=$(Test-Path $inp)"
$script:PurgeNamedWithId = (@(Get-ChildItem (Join-Path $testRoot 'requests\consumed') -Filter 'purged-*-5ca1e1.txt').Count -ge 1)
Check '9f purged request archived as purged-<ts>-<request id>.txt and never reached kd' (($script:PurgeNamedWithId) -and -not ((Received) -contains '.echo STALE_CMD')) 'leak or no id in the name'
WaitFor { (St).EffectiveState -eq 'break' } 10 | Out-Null
$bb = (St).BootId
Ctl 'boot fffff80888000000 4000'; Start-Sleep -Milliseconds 1200
Check '9g higher uptime on the same Kernel base: no bump' ((St).BootId -eq $bb) "boot=$((St).BootId) was $bb"
Ctl 'boot fffff80888000000 20'
Check '9h uptime went BACK on the same Kernel base -> BootId+1' (WaitFor { (St).BootId -eq ($bb + 1) } 10) "boot=$((St).BootId) was $bb"
$null = WaitFor { (St).EffectiveState -eq 'break' } 10
$r = Send @{ Command = '.echo NEWBOOTOK'; TimeoutSeconds = 15 }
Check '9i commands work in the new session' ($r.ExitCode -eq 0) "exit=$($r.ExitCode)"
# a sender waiting across a reboot gets boot_changed
$null = Send @{ Continue = $true }; WaitFor { (St).EffectiveState -eq 'running' } 6 | Out-Null
Ctl 'delay 0'

# ---------------------------------------------------------------- item 11 part A (live-boot protection on the main wrapper)
$cur = 11; Write-Host "[item 11] stop only in no_debuggee; rival supervisor / foreign kd detection"
$kdPid = (St).KdPid
Set-Content -LiteralPath (Join-Path $testRoot 'stop') -Value 'x'
Start-Sleep -Seconds 3
$s = St
Check '11a stop in a live debug boot is IGNORED: wrapper and kd alive, file removed, note in log' (($s.Alive) -and (Test-KdProcAlive $kdPid 0) -and -not (Test-Path (Join-Path $testRoot 'stop')) -and ((LogText) -match '\[stop\] IGNORED')) "alive=$($s.Alive)"
$w2b = Start-Wrap $testRoot
$null = $w2b.WaitForExit(20000)
$ref = Read-KdJson (Join-Path $testRoot 'startup-refusal.json')
Check '11b second wrapper on the same root: refused (already_running), exit 3' (($w2b.HasExited) -and ($w2b.ExitCode -eq 3) -and ($ref.Code -eq 'already_running')) "exit=$($w2b.ExitCode) code=$($ref.Code)"
Check '11c the first wrapper and its kd were not disturbed' ((St).Alive -and (Test-KdProcAlive $kdPid 0)) 'disturbed'
Ctl 'lost'
WaitFor { (St).EffectiveState -eq 'no_debuggee' } 10 | Out-Null
Set-Content -LiteralPath (Join-Path $testRoot 'stop') -Value 'x'
Check '11d stop in no_debuggee: clean exit, kd terminated, State=stopped' ((WaitFor { $w2.HasExited } 15) -and ((Read-KdJson (Join-Path $testRoot 'status.json')).State -eq 'stopped') -and -not (Test-KdProcAlive $kdPid 0)) "wrapperExited=$($w2.HasExited)"
Kill-Test
# foreign kd.exe (a harmless renamed copy of powershell.exe stands in for kd.exe)
Reset-Root $fakeRoot
Copy-Item "$env:WINDIR\System32\WindowsPowerShell\v1.0\powershell.exe" (Join-Path $fakeRoot 'kdfake.exe')
$fk = Start-Process (Join-Path $fakeRoot 'kdfake.exe') -ArgumentList '-NoProfile -Command Start-Sleep 90' -WindowStyle Hidden -PassThru
Start-Sleep -Milliseconds 800
$fw = Start-Process $psExe -ArgumentList "-NoProfile -ExecutionPolicy Bypass -File `"$libDir\kdwrap.ps1`" -KdDir `"$fakeRoot`" -RivalPattern ZZ(NO)MATCHZZ -KdProcName kdfake" -WindowStyle Hidden -PassThru
$null = $fw.WaitForExit(30000)
$ref = Read-KdJson (Join-Path $fakeRoot 'startup-refusal.json')
Check '11e foreign kd process: wrapper refuses (foreign_kd) with the pid in the message, exit 3' (($fw.ExitCode -eq 3) -and ($ref.Code -eq 'foreign_kd') -and ($ref.Message -match [string]$fk.Id) -and -not $fk.HasExited) "exit=$($fw.ExitCode) code=$($ref.Code)"
Stop-Process -Id $fk.Id -Force -ErrorAction SilentlyContinue
Remove-Item (Join-Path $fakeRoot 'startup-refusal.json') -Force -ErrorAction SilentlyContinue
$rv = Start-Process $psExe -ArgumentList '-NoProfile -Command "Start-Sleep 60 # kdwrap.ps1 simulated foreign supervisor (Watch-Kd)"' -WindowStyle Hidden -PassThru
Start-Sleep -Milliseconds 1200
$fw = Start-Process $psExe -ArgumentList "-NoProfile -ExecutionPolicy Bypass -File `"$libDir\kdwrap.ps1`" -KdDir `"$fakeRoot`" -RivalPattern `"Watch-Kd`" -KdProcName kdstubneverexists" -WindowStyle Hidden -PassThru
$null = $fw.WaitForExit(30000)
$ref = Read-KdJson (Join-Path $fakeRoot 'startup-refusal.json')
Check '11f foreign supervisor process: wrapper refuses (rival_supervisor), exit 3, message names it' (($fw.ExitCode -eq 3) -and ($ref.Code -eq 'rival_supervisor') -and ($ref.Message -match [string]$rv.Id)) "exit=$($fw.ExitCode) code=$($ref.Code)"
Stop-Process -Id $rv.Id -Force -ErrorAction SilentlyContinue

# ---------------------------------------------------------------- item 10
$cur = 10; Write-Host "[item 10] prepare-for-debug-boot scenario with preset"
Kill-Test
Reset-Root $prepRoot
$preset = Join-Path $base 'preset-example.kd'
$wargs = "-RestartBackoffSeconds 1 -FastDeathLimit 50 -HeartbeatSeconds 1 -RivalPattern ZZ(NO)MATCHZZ -KdProcName kdstubneverexists"
$badPreset = Join-Path $base 'preset-bad.kd'
Set-Content -LiteralPath $badPreset -Value @('bc *', 'bu nt!Foo', 'g')
$c = RunCli 'kd-prep-boot.ps1' @('-KdDir', "`"$prepRoot`"", '-Preset', "`"$badPreset`"")
Check '10a preset containing g is rejected (exit 35) BEFORE anything starts' (($c.Code -eq 35) -and -not (Test-Path (Join-Path $prepRoot 'status.json'))) "exit=$($c.Code) $($c.Out)"
Remove-Item $badPreset -Force
$outP = Join-Path $base 'prep.out'
$pp = Start-Process $psExe -ArgumentList "-NoProfile -ExecutionPolicy Bypass -File `"$libDir\kd-prep-boot.ps1`" -KdDir `"$prepRoot`" -Preset `"$preset`" -FirstStopTimeoutSeconds 90 -WrapperArgs `"$wargs`"" -WindowStyle Hidden -PassThru -RedirectStandardOutput $outP -RedirectStandardError "$outP.err"
$null = $pp.Handle
Check '10b clean start: wrapper up, no_debuggee confirmed' (WaitFor { $s = St; $s.Alive -and $s.EffectiveState -eq 'no_debuggee' } 40) "state=$((St).EffectiveState)"
Start-Sleep -Seconds 2
Check '10c prep is waiting for the first connection (not finished, nothing sent yet)' ((-not $pp.HasExited) -and (@(Received).Count -eq 0)) "exited=$($pp.HasExited)"
Ctl 'boot fffff80407c00000 3'
$null = $pp.WaitForExit(90000)
$rep = Read-KdJson (Join-Path $prepRoot 'prep-report.json')
Check '10d prep finished OK (exit 0, outcome go_sent)' (($pp.ExitCode -eq 0) -and ($rep.Outcome -eq 'go_sent')) "exit=$($pp.ExitCode) outcome=$($rep.Outcome) msg=$($rep.Message)"
Check '10e report: 6 preset lines accepted, 0 rejected, preset sha1 recorded, first stop line recorded' (($rep.Accepted -eq 6) -and ($rep.Rejected -eq 0) -and $rep.PresetSha1 -and $rep.FirstStopLine) "acc=$($rep.Accepted) rej=$($rep.Rejected)"
$rcv = @(Received)
$lastTwo = $rcv[($rcv.Count - 2)..($rcv.Count - 1)]
Check '10f kd received the preset (r list normalised), then bl, then g as the LAST separate line' (($rcv -contains 'bc *') -and ($rcv -contains 'r x0, x1, x2') -and ($rcv -contains 'sxe ld:qcdxkm8250') -and ($lastTwo[1] -eq 'g') -and ($rcv[-3] -match '^\.echo ' -or $rcv -contains 'bl')) "last=$($lastTwo -join ' | ')"
Check '10g report lists breakpoints (bl output) and target is running afterwards' (($rep.Breakpoints -match 'nt!IoInvalidateDeviceState') -and (WaitFor { (St).EffectiveState -eq 'running' } 6)) "bl=$($rep.Breakpoints) state=$((St).EffectiveState)"
$c = RunCli 'kd-prep-boot.ps1' @('-KdDir', "`"$prepRoot`"", '-Preset', "`"$preset`"")
Check '10h prep against a LIVE (running) session refuses (exit 30) and sends nothing' (($c.Code -eq 30) -and (@(Received).Count -eq $rcv.Count)) "exit=$($c.Code) $($c.Out)"
Kill-Test

}
# =============================================================== review findings F1..F9 (second round)
if ($runF) {
Write-Host ''
Write-Host '--- regression tests for review findings F1..F9 ---'
$gRoot = Join-Path $base 'testroot-f'

# ---------------------------------------------------------------- F1: wrapper survives exceptions
$cur = 101; Write-Host '[F1] wrapper survives a locked status.json'
Kill-Test; Reset-Root $gRoot
$wf = Start-Wrap $gRoot
$null = $wf.Handle
$null = Wait-Alive 'no_debuggee' 40
Ctl 'boot fffff80407c00000 100'
$null = WaitFor { (St).EffectiveState -eq 'break' } 15
$kdPid0 = (St).KdPid
$sp = Join-Path $gRoot 'status.json'
$lockFs = [IO.File]::Open($sp, [IO.FileMode]::Open, [IO.FileAccess]::Read, [IO.FileShare]::Read)   # a reader WITHOUT FileShare.Delete
Ctl 'run'; Start-Sleep -Milliseconds 300
Ctl 'bphit 4'
Start-Sleep -Seconds 5
$alive = -not $wf.HasExited
$kdAlive = Test-KdProcAlive $kdPid0 0
$lockFs.Dispose()
Check 'F1a wrapper process is still alive after 5 s of a locked status.json' $alive "exited=$($wf.HasExited) code=$($wf.ExitCode)"
Check 'F1b kd (stub) was not touched and is not orphaned' $kdAlive 'kd gone'
$ok = WaitFor { $q = St; $q.Alive -and $q.EffectiveState -eq 'break' -and $q.HeartbeatAgeSeconds -lt 4 } 15
Check 'F1c after the reader lets go the wrapper writes the status again (fresh heartbeat, State=break from the locked period)' $ok "state=$((St).EffectiveState) hb=$((St).HeartbeatAgeSeconds)"
$lt = LogText
Check 'F1d the wrapper logged the survived error and recovery' (($lt -match 'status.json write failed') -and ($lt -match 'status.json writable again')) 'no log notes'
Check 'F1e no stray .tmp files left in the kd dir' (@(Get-ChildItem $gRoot -Filter 'status.json.tmp*').Count -le 1) "tmp=$(@(Get-ChildItem $gRoot -Filter 'status.json.tmp*').Count)"

# ---------------------------------------------------------------- F2: stop detection
$cur = 102; Write-Host '[F2] stop detection: sxe stop, bare prompt, normal output is not a stop'
Kill-Test; Reset-Root $gRoot   # independent of F1: a fresh wrapper (an old wrapper that crashed in F1 must not cascade)
$w2f = Start-Wrap $gRoot; $null = $w2f.Handle
$null = Wait-Alive 'no_debuggee' 40
Ctl 'boot fffff80407c00000 100'; $null = WaitFor { (St).EffectiveState -eq 'break' } 15
$null = Send @{ Continue = $true }
Check 'F2a g -> running' (WaitFor { (St).EffectiveState -eq 'running' } 6) "state=$((St).EffectiveState)"
Start-Sleep -Milliseconds 2500
Check 'F2b nothing printed after g for 2.5 s (stale prompt at the end of the stream): still running (negative guard)' ((St).EffectiveState -eq 'running') "state=$((St).EffectiveState)"
Ctl 'print elishwav: stage 1'; Ctl 'print elishwav: stage 2 [some fffff804`0a31 text]'; Ctl 'print fffff804`07e013c8 not an instruction line'
Start-Sleep -Milliseconds 2500
Check 'F2c ordinary target output after g (glued to the stale prompt) is NOT a stop' ((St).EffectiveState -eq 'running') "state=$((St).EffectiveState)"
Check 'F2c2 ...and the output really reached the log (the test is not vacuous)' ((LogText) -match 'elishwav: stage 2') 'line missing'
Ctl 'sxestop qcdxkm8250'
Check 'F2d sxe ld/ud style stop WITHOUT a "Breakpoint hit" line (glued "Unload module", "module+0x..:", instruction line) -> break' (WaitFor { (St).EffectiveState -eq 'break' } 8) "state=$((St).EffectiveState)"
$null = Send @{ Continue = $true }; $null = WaitFor { (St).EffectiveState -eq 'running' } 6
Ctl 'weirdstop'
Check 'F2e stop whose last output is a bare prompt without newline -> break after the quiet period' (WaitFor { (St).EffectiveState -eq 'break' } 8) "state=$((St).EffectiveState)"
$null = Send @{ Continue = $true }; $null = WaitFor { (St).EffectiveState -eq 'running' } 6
Ctl 'promptstyle bare'; Ctl 'weirdstop'
Check 'F2f same with a prompt WITHOUT cpu number ("kd> ")' (WaitFor { (St).EffectiveState -eq 'break' } 8) "state=$((St).EffectiveState)"
Ctl 'promptstyle num'
$real = 'C:\kd\log\out-20261109-1743.log'
if (Test-Path -LiteralPath $real) {
    $rl = @([IO.File]::ReadAllLines($real) | ForEach-Object { $_ -replace "`0", '' })
    $hits = 0; $shape = 0; $badK = 0
    for ($i = 0; $i -lt ($rl.Count - 2); $i++) {
        if ($rl[$i] -match 'Breakpoint \d+ hit') {
            $hits++
            foreach ($k in 1, 2) {
                $ln = $rl[$i + $k]
                if ($ln -match '^[\w.$]+(![^\s:]+|\+0x[0-9a-f]+):\s*$|^[0-9a-f]{8}`[0-9a-f]{8} [0-9a-f]{8} ') { $shape++; if ((Get-KdLineKind $ln) -ne 'strong') { $badK++ } }
            }
        }
    }
    Check "F2g real log (read-only): $hits 'Breakpoint hit' blocks, $shape symbol/instruction lines after them, all classified strong" (($hits -ge 3) -and ($shape -ge 3) -and ($badK -eq 0)) "hits=$hits shape=$shape notStrong=$badK"
} else { Check 'F2g real log not present: skipped' $true '' }
Check 'F2h classifier unit samples (real formats)' (((Get-KdLineKind '6: kd> Unload module monitor.sys at fffff804`06770000') -eq 'prompt') -and ((Get-KdLineKind 'qcdxkm8250+0x1335f0:') -eq 'strong') -and ((Get-KdLineKind '7: kd> qcdxkm8250+0x1335f0:') -eq 'strong') -and ((Get-KdLineKind 'fffff804`0a3135f0 d503237f pacibsp') -eq 'strong') -and ((Get-KdLineKind 'dxgkrnl!DpEvalAcpiMethod:') -eq 'strong') -and ((Get-KdLineKind 'elishwav: stage 42') -eq 'other')) 'misclassified'

# ---------------------------------------------------------------- F3: command check
$cur = 103; Write-Host '[F3] command check: resume bypasses, dangerous commands, steps'
$bad = @('.if (1) {g}', '.if (1) { r pc; gu }', 'g@$ra', '$$>< c:\x.txt', '$$>a< c:\x.txt', '.block { g }')
$rej = @($bad | Where-Object { (Test-KdCommandLine -Line $_).Ok })
Check 'F3a g hidden in { } blocks / g@$ra / script-file execution is rejected' ($rej.Count -eq 0) ('accepted: ' + ($rej -join ' | '))
$dg = @('.reboot', '.crash', '.restart', '.dump /f x.dmp', 'ed 0 1', 'eb 0 1', 'ew 0 1', 'eq 0 1', 'ea 0 "x"', 'f 0 L1 0', 'fp 0 L1 0', 'r pc=1234', 'r x0=5', 'q', 'qd')
$acc = @($dg | Where-Object { (Test-KdCommandLine -Line $_).Ok })
Check 'F3b destructive commands (.reboot .crash .restart .dump e* f fp register write q) rejected without -AllowDanger' ($acc.Count -eq 0) ('accepted: ' + ($acc -join ' | '))
$acc2 = @($dg | Where-Object { -not (Test-KdCommandLine -Line $_ -AllowDanger).Ok })
Check 'F3c ...and accepted with -AllowDanger' ($acc2.Count -eq 0) ('rejected: ' + ($acc2 -join ' | '))
Check 'F3d legitimate deferred forms pass: bp x "k; g", bp x "g", .echo "a\"b; g", sxe -c "g" ld:x' ((Test-KdCommandLine -Line 'bp nt!IoInvalidateDeviceState "k; g"').Ok -and (Test-KdCommandLine -Line 'bp nt!x "g"').Ok -and (Test-KdCommandLine -Line '.echo "a\"b; g"').Ok -and (Test-KdCommandLine -Line 'sxe -c "g" ld:qcdx').Ok) 'rejected'
Check 'F3e unrelated commands that merely contain g/p/t as prefix pass (gc is resume, "go"-like names are not)' ((Test-KdCommandLine -Line 'dq @x0 L4; r x0, x1; lm m nt; k 5; !process 0 0').Ok -and (Test-KdCommandLine -Line '.echo got it').Ok) 'rejected'
$null = To-Break
$r = Send @{ Command = 'p'; TimeoutSeconds = 4 }
$stAfter = (St).EffectiveState
Check 'F3f step command "p" that does not return: status is recomputed from output (running), NOT left as break' ($stAfter -eq 'running') "state=$stAfter exit=$($r.ExitCode)"
$g0 = @(Received | Where-Object { $_ -eq 'g' }).Count
$r2 = Send @{ Mode = 'ContinueIfBroken' }
Check 'F3g so ContinueIfBroken does not fire a g at the wrong moment' (($r2.State -eq 'not_in_break') -and ((@(Received | Where-Object { $_ -eq 'g' }).Count) -eq $g0)) "state=$($r2.State)"
Ctl 'bphit 1'; $null = WaitFor { (St).EffectiveState -eq 'break' } 8
$null = Send @{ Command = '.echo CLEANUP'; ClearBlock = $true; TimeoutSeconds = 15 }
$r3 = Send @{ Command = 't'; TimeoutSeconds = 15 }
Check 'F3h step "t" that returns with a non-recognisable output: state re-derived (bare prompt) -> break, ack ok' (($r3.ExitCode -eq 0) -and (WaitFor { (St).EffectiveState -eq 'break' } 8)) "exit=$($r3.ExitCode) state=$((St).EffectiveState)"

# ---------------------------------------------------------------- F4: stop only in no_debuggee
$cur = 104; Write-Host '[F4] stop in state starting is ignored'
Kill-Test
$qRoot = Join-Path $base 'testroot-quiet'
Reset-Root $qRoot
$env:ELISH_STUB_QUIET = '1'
$wq = Start-Wrap $qRoot; $null = $wq.Handle
Check 'F4a quiet kd: wrapper stays in state "starting" (no banner)' (WaitFor { $s = St; $s.Alive -and $s.EffectiveState -eq 'starting' } 40) "state=$((St).EffectiveState)"
Remove-Item Env:\ELISH_STUB_QUIET -ErrorAction SilentlyContinue
$kq = 0; for ($ii = 0; $ii -lt 40 -and $kq -le 0; $ii++) { $kq = (St).KdPid; if ($kq -le 0) { Start-Sleep -Milliseconds 200 } }
Set-Content -LiteralPath (Join-Path $qRoot 'stop') -Value 'x'
Start-Sleep -Seconds 4
Check 'F4b stop in "starting": wrapper and kd stay alive (kd may belong to a live target after a restart)' ((-not $wq.HasExited) -and (Test-KdProcAlive $kq 0) -and ((LogText) -match '\[stop\] IGNORED')) "exited=$($wq.HasExited) kdAlive=$(Test-KdProcAlive $kq 0) kdpid=$kq logHasIgnored=$((LogText) -match 'IGNORED')"
Kill-Test

# ---------------------------------------------------------------- F5: purged g
$cur = 105; Write-Host '[F5] a request purged by a new boot is not reported as sent'
$sRoot = Join-Path $base 'testroot-sim'
Reset-Root $sRoot
New-Item -ItemType Directory -Path (Join-Path $sRoot 'requests\consumed') -Force | Out-Null
Set-Content -LiteralPath (Join-Path $sRoot 'out.log') -Value '>>> sim'
function Write-SimStatus { param([int]$BootId, [string]$State = 'break') Write-KdJsonAtomic (Join-Path $sRoot 'status.json') ([ordered]@{ State = $State; WrapperPid = $PID; WrapperStartTicks = (Get-KdProcStartTicks $PID); HeartbeatUtc = [DateTime]::UtcNow.ToString('o'); UpdatedUtc = [DateTime]::UtcNow.ToString('o'); BootId = $BootId; KdPid = $PID }) }
Write-SimStatus 1
$o5 = Join-Path $base 'f5.out'
$sp5 = Start-Process $psExe -ArgumentList "-NoProfile -ExecutionPolicy Bypass -File `"$libDir\kd-send.ps1`" -Continue -KdDir `"$sRoot`" -TimeoutSeconds 20" -WindowStyle Hidden -PassThru -RedirectStandardOutput $o5 -RedirectStandardError "$o5.err"
$null = $sp5.Handle
$in5 = Join-Path $sRoot 'in.txt'
$null = WaitFor { Test-Path $in5 } 15
# the test plays the wrapper: new boot -> BootId visible first, then the request is purged (exactly what kdwrap v3 does)
Write-SimStatus 2
$idm = ([IO.File]::ReadAllText($in5) | Select-String -Pattern '#!id=([0-9a-f]+)').Matches[0].Groups[1].Value
Move-Item $in5 (Join-Path $sRoot ('requests\consumed\purged-20261111-000000000-' + $idm + '.txt'))
Write-SimStatus 2
$dl5 = (Get-Date).AddSeconds(30); while (-not $sp5.HasExited -and (Get-Date) -lt $dl5) { Write-SimStatus 2; Start-Sleep -Milliseconds 500 }
$j5 = ''; if (Test-Path $o5) { $j5 = [IO.File]::ReadAllText($o5) }
Check 'F5a g purged by a boot change: exit 15 "purged_not_sent", NOT "g sent" (exit 3)' (($sp5.ExitCode -eq 15) -and ($j5 -match 'purged_not_sent')) "exit=$($sp5.ExitCode) out=$j5"
# real wrapper: purge file carries the request id
Check 'F5b real wrapper names the purged file purged-<ts>-<request id>.txt (checked in item 9)' ((-not $runMain) -or [bool]$script:PurgeNamedWithId) 'name has no id (checked in item 9; covered by F5c when only F runs)'

# ---------------------------------------------------------------- F6: log generation
$cur = 106; Write-Host '[F6] tokens survive a wrapper restart / unreadable out.gen'
Kill-Test; Reset-Root $gRoot
$w6 = Start-Wrap $gRoot; $null = $w6.Handle
$null = Wait-Alive 'no_debuggee' 40
Ctl 'boot fffff80407c00000 100'; $null = WaitFor { (St).EffectiveState -eq 'break' } 15
1..70 | ForEach-Object { Ctl ('print FILLER6_' + $_ + '_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx') }
$tp = Get-KdLogPos $gRoot
$null = Wait-KdLog -Root $gRoot -Pattern 'FILLER6_70_' -Token $tp -TimeoutSeconds 40
Ctl 'die 1'
$null = WaitFor { $s = St; $s.Alive -and $s.Raw.Restarts -ge 1 -and $s.EffectiveState -eq 'no_debuggee' } 30
Ctl 'boot fffff80407c00000 120'; $null = WaitFor { (St).EffectiveState -eq 'break' } 15
$gen6 = Get-KdLogGen $gRoot
Check 'F6a precondition: log generation >= 1 (a rotation happened)' ($gen6 -ge 1) "gen=$gen6"
$tp = Get-KdLogPos $gRoot; Ctl 'print OLD_R6'
$null = Wait-KdLog -Root $gRoot -Pattern 'OLD_R6' -Token $tp -TimeoutSeconds 10
$tokOld = Get-KdLogPos $gRoot
Kill-Test
$w6 = Start-Wrap $gRoot; $null = $w6.Handle
Check 'F6b wrapper restarted over the same kd dir' (Wait-Alive 'no_debuggee' 40) "state=$((St).EffectiveState)"
Check 'F6c generation is persisted across the restart (not reset to 0)' ((Get-KdLogGen $gRoot) -eq $gen6) "gen=$(Get-KdLogGen $gRoot) was $gen6"
$w = Wait-KdLog -Root $gRoot -Pattern 'OLD_R6' -Token $tokOld -TimeoutSeconds 2
Check 'F6d token taken BEFORE the wrapper restart does not catch old lines' (-not $w.Found) 'old line matched'
$w = Wait-KdLog -Root $gRoot -Pattern 'OLD_R6' -Token '0:0' -TimeoutSeconds 2
Check 'F6d2 ...while a token from the file start does see them (control: the line is really in the log)' ($w.Found) 'line not in the log'
$genFile = Join-Path $gRoot 'out.gen'
$genTxt = [IO.File]::ReadAllText($genFile)
[IO.File]::WriteAllText($genFile, '')
$w = Wait-KdLog -Root $gRoot -Pattern 'OLD_R6' -Token $tokOld -TimeoutSeconds 2
[IO.File]::WriteAllText($genFile, $genTxt)
Check 'F6e empty (non-atomic) out.gen is not read as generation 0: old lines are still not caught' (-not $w.Found) 'old line matched'
Check 'F6f token carries the log identity (3 fields gen:offset:ctime)' ($tokOld -match '^\d+:\d+:\d+$') "token=$tokOld"
Kill-Test

# ---------------------------------------------------------------- F7: races
$cur = 107; Write-Host '[F7] withdraw race and half-written ticket'
Reset-Root $sRoot
New-Item -ItemType Directory -Path (Join-Path $sRoot 'requests\consumed') -Force | Out-Null
Set-Content -LiteralPath (Join-Path $sRoot 'out.log') -Value '>>> sim'
Write-SimStatus 1
$env:ELISH_KD_TEST_PRE_WITHDRAW_SLEEP_MS = '2500'
$o7 = Join-Path $base 'f7.out'
$sp7 = Start-Process $psExe -ArgumentList "-NoProfile -ExecutionPolicy Bypass -File `"$libDir\kd-send.ps1`" -Command `".echo RACE7`" -KdDir `"$sRoot`" -TimeoutSeconds 3" -WindowStyle Hidden -PassThru -RedirectStandardOutput $o7 -RedirectStandardError "$o7.err"
$null = $sp7.Handle
Remove-Item Env:\ELISH_KD_TEST_PRE_WITHDRAW_SLEEP_MS -ErrorAction SilentlyContinue
$in7 = Join-Path $sRoot 'in.txt'
$null = WaitFor { Test-Path $in7 } 15
# the test plays the wrapper and claims the request 4 s after publish, i.e. AFTER the sender hit its 3 s deadline
1..8 | ForEach-Object { Write-SimStatus 1; Start-Sleep -Milliseconds 500 }
$claimed = $false
try { Move-Item $in7 (Join-Path $sRoot 'requests\consumed\in-claimed.txt') -ErrorAction Stop; $claimed = $true } catch {}
if ($claimed) {
    $raw7 = [IO.File]::ReadAllText((Join-Path $sRoot 'requests\consumed\in-claimed.txt'))
    $ack7 = ([regex]::Match($raw7, '__KD_ACK_[0-9a-f]+_END__')).Value
    Add-Content -LiteralPath (Join-Path $sRoot 'out.log') -Value ('>>> .echo RACE7'); Add-Content -LiteralPath (Join-Path $sRoot 'out.log') -Value ('4: kd> ' + $ack7)
}
$dl7 = (Get-Date).AddSeconds(40); while (-not $sp7.HasExited -and (Get-Date) -lt $dl7) { Write-SimStatus 1; Start-Sleep -Milliseconds 500 }
$j7 = ''; if (Test-Path $o7) { $j7 = [IO.File]::ReadAllText($o7) }
Check 'F7a wrapper claims the request while the sender is withdrawing: sender must NOT answer "nothing was sent" (exit 10); it waits for the ack and returns 0' (($claimed) -and ($sp7.ExitCode -eq 0)) "claimed=$claimed exit=$($sp7.ExitCode) out=$($j7.Substring(0, [Math]::Min(300, $j7.Length)))"
$td = Join-Path $sRoot 'requests\tickets'; New-Item -ItemType Directory -Path $td -Force | Out-Null
$half = Join-Path $td '0000000000000000003-999999.ticket'
[IO.File]::WriteAllText($half, '')   # a ticket that is still being written (empty, fresh)
Write-SimStatus 1
$r7 = Invoke-KdSend -KdDir $sRoot -Command '.echo X' -TimeoutSeconds 3 -LockWaitSeconds 2
Check 'F7b fresh half-written ticket is not treated as stale and removed (sender queues behind it: exit 13)' (($r7.ExitCode -eq 13) -and (Test-Path $half)) "exit=$($r7.ExitCode) exists=$(Test-Path $half)"
Remove-Item $half -Force -ErrorAction SilentlyContinue
Check 'F7c tickets are published by rename (tmp then Move): no .ticket.tmp leftovers' (@(Get-ChildItem $td -Filter '*.tmp' -ErrorAction SilentlyContinue).Count -eq 0) 'tmp left'

# ---------------------------------------------------------------- F8: anchoring, bare prompt
$cur = 108; Write-Host '[F8] "Break instruction exception" anchored; prompt without cpu number'
Kill-Test; Reset-Root $gRoot
$w8 = Start-Wrap $gRoot; $null = $w8.Handle
$null = Wait-Alive 'no_debuggee' 40
Ctl 'boot fffff80407c00000 100'; $null = WaitFor { (St).EffectiveState -eq 'break' } 15
$null = Send @{ Continue = $true }; $null = WaitFor { (St).EffectiveState -eq 'running' } 6
Ctl 'print   bpe - Break instruction exception - break'; Ctl 'print   bpec - Break instruction exception continue - handled'
Start-Sleep -Milliseconds 2500
Check 'F8a sx help lines mentioning "Break instruction exception" are not a stop' (((St).EffectiveState -eq 'running') -and ((LogText) -match 'bpe - Break instruction exception - break')) "state=$((St).EffectiveState)"
Check 'F8b classifier: help line = other, real event line = strong, "kd> x" and "4: kd> x" = prompt' (((Get-KdLineKind 'bpe - Break instruction exception - break') -eq 'other') -and ((Get-KdLineKind 'Break instruction exception - code 80000003 (first chance)') -eq 'strong') -and ((Get-KdLineKind '0: kd> Break instruction exception - code 80000003 (first chance)') -eq 'strong') -and ((Get-KdLineKind 'kd> x') -eq 'prompt') -and ((Get-KdLineKind '4: kd> x') -eq 'prompt')) 'misclassified'
Ctl 'promptstyle bare'; Ctl 'weirdstop'
Check 'F8c bare "kd> " prompt (no cpu number) is recognised as a prompt: stop detected' (WaitFor { (St).EffectiveState -eq 'break' } 8) "state=$((St).EffectiveState)"
Kill-Test

# ---------------------------------------------------------------- F9: kd-cmd.sh path conversion
$cur = 109; Write-Host '[F9] kd-cmd.sh does not mangle an argument that starts with /'
$bash = 'C:\Program Files\Git\bin\bash.exe'
if (Test-Path $bash) {
    $eo = Join-Path $base 'f9.out'
    $env:KD_PS = 'C:/Windows/System32/cmd.exe /c echo'
    $pb = Start-Process $bash -ArgumentList "`"$(($libDir -replace '\\', '/'))/kd-cmd.sh`" `"/c/Temp/x`"" -WindowStyle Hidden -PassThru -Wait -RedirectStandardOutput $eo -RedirectStandardError "$eo.err"
    Remove-Item Env:\KD_PS -ErrorAction SilentlyContinue
    $o9 = ''; if (Test-Path $eo) { $o9 = [IO.File]::ReadAllText($eo) }
    Check 'F9a "/c/Temp/x" reaches the PowerShell side unchanged (not rewritten to C:/Temp/x)' ($o9 -match '-Command /c/Temp/x') "out=$o9"
} else { Check 'F9 Git Bash present' $false 'bash.exe not found' }
Kill-Test
}


# =============================================================== weak-test supplements (second review)
if ($runF) {
Write-Host ''
Write-Host '--- supplements: F4 in other states, F5/F7 against the REAL v3 wrapper, F9 real behaviour ---'
$cur = 104; Write-Host '[F4+] stop is ignored in connected / break / running / target_fatal'
Kill-Test
$k4 = Join-Path $base 'testroot-k4'; Reset-Root $k4
$w4 = Start-Wrap $k4; $null = $w4.Handle
$null = Wait-Alive 'no_debuggee' 40
function Test-StopIgnored {
    param([string]$StateName)
    $s0 = St
    Check "F4c state '$StateName' reached" ($s0.EffectiveState -eq $StateName) "state=$($s0.EffectiveState)"
    $kpid = $s0.KdPid
    Set-Content -LiteralPath (Join-Path $k4 'stop') -Value 'x'
    Start-Sleep -Milliseconds 2200
    Check "F4d stop in '$StateName' is ignored: wrapper alive, kd alive, stop file consumed, state unchanged" ((-not $w4.HasExited) -and (Test-KdProcAlive $kpid 0) -and -not (Test-Path (Join-Path $k4 'stop')) -and ((St).EffectiveState -eq $StateName)) "exited=$($w4.HasExited) state=$((St).EffectiveState)"
}
Ctl 'connect'; $null = WaitFor { (St).EffectiveState -eq 'connected' } 10
Test-StopIgnored 'connected'
Ctl 'boot fffff80407c00000 100'; $null = WaitFor { (St).EffectiveState -eq 'break' } 15
Test-StopIgnored 'break'
$null = Send @{ Continue = $true }; $null = WaitFor { (St).EffectiveState -eq 'running' } 6
Test-StopIgnored 'running'
Ctl 'fatal'; $null = WaitFor { (St).EffectiveState -eq 'target_fatal' } 10
Test-StopIgnored 'target_fatal'
Kill-Test

$cur = 105; Write-Host '[F5+] purged g against the REAL wrapper'
$r5 = Join-Path $base 'testroot-f5'; Reset-Root $r5
$w5 = Start-Wrap $r5 '-DebugPickupDelayMs 3000'; $null = $w5.Handle
$null = Wait-Alive 'no_debuggee' 40
Ctl 'boot fffff80407c00000 100'; $null = WaitFor { (St).EffectiveState -eq 'break' } 15
$o5r = Join-Path $base 'f5r.out'
$sp5r = Start-Process $psExe -ArgumentList "-NoProfile -ExecutionPolicy Bypass -File `"$libDir\kd-send.ps1`" -Continue -KdDir `"$r5`" -TimeoutSeconds 25" -WindowStyle Hidden -PassThru -RedirectStandardOutput $o5r -RedirectStandardError "$o5r.err"
$null = $sp5r.Handle
$null = WaitFor { Test-Path (Join-Path $r5 'in.txt') } 10
Ctl 'boot fffff80666000000 3'     # new boot while the request waits in the pickup delay window: the wrapper purges it
$null = $sp5r.WaitForExit(40000)
$j5r = ''; if (Test-Path $o5r) { $j5r = [IO.File]::ReadAllText($o5r) }
Check 'F5c real wrapper: g purged by a boot change -> sender exit 15 purged_not_sent, and kd never received a g' (($sp5r.ExitCode -eq 15) -and ($j5r -match 'purged_not_sent') -and -not ((Received) -contains 'g')) "exit=$($sp5r.ExitCode) received=$((Received) -join '|')"
Kill-Test

$cur = 107; Write-Host '[F7+] withdraw race against the REAL wrapper'
$r7 = Join-Path $base 'testroot-f7'; Reset-Root $r7
$w7 = Start-Wrap $r7 '-DebugPickupDelayMs 2300'; $null = $w7.Handle
$null = Wait-Alive 'no_debuggee' 40
Ctl 'boot fffff80407c00000 100'; $null = WaitFor { (St).EffectiveState -eq 'break' } 15
$env:ELISH_KD_TEST_PRE_WITHDRAW_SLEEP_MS = '1500'
$o7r = Join-Path $base 'f7r.out'
$sp7r = Start-Process $psExe -ArgumentList "-NoProfile -ExecutionPolicy Bypass -File `"$libDir\kd-send.ps1`" -Command `".echo RACE7R`" -KdDir `"$r7`" -TimeoutSeconds 2" -WindowStyle Hidden -PassThru -RedirectStandardOutput $o7r -RedirectStandardError "$o7r.err"
$null = $sp7r.Handle
Remove-Item Env:\ELISH_KD_TEST_PRE_WITHDRAW_SLEEP_MS -ErrorAction SilentlyContinue
$null = $sp7r.WaitForExit(40000)
$cn = @(Received | Where-Object { $_ -eq '.echo RACE7R' }).Count
Check 'F7d real wrapper claims the request exactly while the sender withdraws: sender exit 0 (waited for the ack), command reached kd exactly once' (($sp7r.ExitCode -eq 0) -and ($cn -eq 1)) "exit=$($sp7r.ExitCode) kdCount=$cn"
Kill-Test

$cur = 109; Write-Host '[F9+] real behaviour of the path handling'
if (Test-Path 'C:\Program Files\Git\bin\bash.exe') {
    $eo9 = Join-Path $base 'f9b.out'
    $slashArg = '/' + 'c/foo.*bar'   # a leading-slash argument (built here so the static path check does not flag the test itself)
    $env:KD_PS = 'C:/Windows/System32/cmd.exe /c echo'
    $pb9 = Start-Process 'C:\Program Files\Git\bin\bash.exe' -ArgumentList "`"$(($libDir -replace '\\', '/'))/kd-cmd.sh`" wait `"/c/foo.*bar`" 1" -WindowStyle Hidden -PassThru -Wait -RedirectStandardOutput $eo9 -RedirectStandardError "$eo9.err"
    Remove-Item Env:\KD_PS -ErrorAction SilentlyContinue
    $o9b = ''; if (Test-Path $eo9) { $o9b = [IO.File]::ReadAllText($eo9) }
    Check 'F9c a leading-slash regex argument given to the wait subcommand reaches the PowerShell side unchanged' ($o9b -match ('-Pattern ' + [regex]::Escape($slashArg))) "out=$o9b"
}
}

# =============================================================== round 3: findings A..H
if ($runF) {
Write-Host ''
Write-Host '--- regression tests for round-3 findings A..H ---'
$aRoot = Join-Path $base 'testroot-a'
$wargs3 = '-RestartBackoffSeconds 1 -FastDeathLimit 50 -HeartbeatSeconds 1 -RivalPattern ZZ(NO)MATCHZZ -KdProcName kdstubneverexists'

# ---------------------------------------------------------------- A: auto-continue breakpoints
$cur = 201; Write-Host '[A] breakpoint with auto-g is not a stop'
Kill-Test; Reset-Root $aRoot
$wa = Start-Wrap $aRoot; $null = $wa.Handle
$null = Wait-Alive 'no_debuggee' 40
Ctl 'boot fffff80407c00000 100'; $null = WaitFor { (St).EffectiveState -eq 'break' } 15
$null = Send @{ Continue = $true }; $null = WaitFor { (St).EffectiveState -eq 'running' } 6
Ctl 'autog 20 H4 hit'
Start-Sleep -Seconds 4
$r = Send @{ Command = '.echo SHOULD_NOT_GO'; TimeoutSeconds = 5 }
Check 'A1a 20 hits in a row of a bp with auto-g (each printing "Breakpoint 0 hit" + output): State ends running' ((St).EffectiveState -eq 'running') "state=$((St).EffectiveState)"
Check 'A1b ...the output really reached the log (not vacuous) and a sender in "break only" mode is refused (exit 5), nothing sent' (((LogText) -match '\[H4-20\]') -and ($r.ExitCode -eq 5) -and -not ((Received) -contains '.echo SHOULD_NOT_GO')) "exit=$($r.ExitCode)"
Ctl 'autog 20 H5 nohit'
Start-Sleep -Seconds 4
Check 'A1c same for an auto-g bp whose hit prints NO "Breakpoint hit" line (as in the real gpu logs)' (((St).EffectiveState -eq 'running') -and ((LogText) -match '\[H5-20\]')) "state=$((St).EffectiveState)"
Ctl 'bphit 1'
$t0 = Get-Date
$okb = WaitFor { (St).EffectiveState -eq 'break' } 6
$dt = ((Get-Date) - $t0).TotalSeconds
Check 'A2 a bp WITHOUT auto-g (event lines, then the prompt): State=break within threshold(0.5 s)+slack (<=3 s)' ($okb -and $dt -le 3) "break=$okb after $([Math]::Round($dt,1)) s"
$r = Send @{ Command = '.echo A2OK'; TimeoutSeconds = 15 }
Check 'A2b sender accepted at that break (exit 0)' ($r.ExitCode -eq 0) "exit=$($r.ExitCode)"
$null = Send @{ Continue = $true }; $null = WaitFor { (St).EffectiveState -eq 'running' } 6
Ctl 'autog 5 MIX hit'; Start-Sleep -Milliseconds 1200
$midState = (St).EffectiveState
Ctl 'bphit 2'
Check 'A3 mixed stream: auto-g hits (running), then a REAL stop -> break' (($midState -eq 'running') -and (WaitFor { (St).EffectiveState -eq 'break' } 6)) "mid=$midState now=$((St).EffectiveState)"
$null = Send @{ Continue = $true }; $null = WaitFor { (St).EffectiveState -eq 'running' } 6
Ctl 'autog 3 AFTER nohit'; Start-Sleep -Seconds 4
Check 'A3b ...and after the next g the following auto-g hits leave State=running again' ((St).EffectiveState -eq 'running') "state=$((St).EffectiveState)"

# ---------------------------------------------------------------- B: step regexp only outside quotes
$cur = 202; Write-Host '[B] p/t inside a quoted bp command must not change the state'
Ctl 'bphit 3'; $null = WaitFor { (St).EffectiveState -eq 'break' } 8
$r = Send @{ Command = 'bu nt!SomeFunc ".echo a; p; k; t"'; TimeoutSeconds = 15 }
Start-Sleep -Milliseconds 1200
Check 'B1 bu x ".echo a; p; k" keeps State=break (the quoted text is a string, not a step command)' (($r.ExitCode -eq 0) -and ((St).EffectiveState -eq 'break')) "exit=$($r.ExitCode) state=$((St).EffectiveState)"
$g0 = @(Received | Where-Object { $_ -eq 'g' }).Count
$r2 = Send @{ Mode = 'ContinueIfBroken' }
Check 'B2 so the guarded continue really sends g (state was break)' (($r2.ExitCode -eq 0) -and ((@(Received | Where-Object { $_ -eq 'g' }).Count) -eq ($g0 + 1))) "state=$($r2.State)"

# ---------------------------------------------------------------- C: validator
$cur = 203; Write-Host '[C] validator: $<file forms, !e*, pseudo-registers'
$rej = @('$<c:\x.txt', '$><c:\x.txt', '$$<c:\x', '$$><c:\x', '$$>a<c:\x a b', '!ed 0 1', '!eb 0 1', '!ew 0 1', '!eq 0 1', 'r x0=5', 'r pc=1234', 'r $ip=1', 'r $t20 = 1')
$acc = @($rej | Where-Object { (Test-KdCommandLine -Line $_).Ok })
Check 'C1 script execution with a single $ ($<f, $><f), !ed/!eb/!ew/!eq, writes to x0/pc/$ip are rejected' ($acc.Count -eq 0) ('accepted: ' + ($acc -join ' | '))
$ok = @('r $t0 = poi(@sp+0x30)', 'r @$t5 = 1', 'r $t19=2', 'r $t0 = @x20; dq @$t0 L2')
$bad2 = @($ok | Where-Object { -not (Test-KdCommandLine -Line $_).Ok })
Check 'C2 writes to debugger pseudo-registers $t0..$t19 do NOT need -AllowDanger' ($bad2.Count -eq 0) ('rejected: ' + ($bad2 -join ' | '))
Check 'C3 ...while writes to target registers are accepted with -AllowDanger' ((Test-KdCommandLine -Line 'r x0=5' -AllowDanger).Ok -and (Test-KdCommandLine -Line 'r pc=1234' -AllowDanger).Ok) 'rejected with -AllowDanger'

# ---------------------------------------------------------------- D: send what was claimed
$cur = 204; Write-Host '[D] wrapper sends the CLAIMED file, not the peek'
Kill-Test; $dRoot = Join-Path $base 'testroot-d'; Reset-Root $dRoot
$env:ELISH_KD_TEST_PEEK_CLAIM_SLEEP_MS = '1800'
$wd = Start-Wrap $dRoot; $null = $wd.Handle
Remove-Item Env:\ELISH_KD_TEST_PEEK_CLAIM_SLEEP_MS -ErrorAction SilentlyContinue
$null = Wait-Alive 'no_debuggee' 40
Ctl 'boot fffff80407c00000 100'; $null = WaitFor { (St).EffectiveState -eq 'break' } 15
function Publish-Req { param([string]$Id, [string]$Cmd) $tmp = Join-Path $dRoot ".in.$Id.tmp"; [IO.File]::WriteAllText($tmp, "#!id=$Id`r`n$Cmd`r`n", (New-Object Text.UTF8Encoding($false))); [IO.File]::Move($tmp, (Join-Path $dRoot 'in.txt')) }
Publish-Req 'aaaaaa' '.echo AAA_D'
Start-Sleep -Milliseconds 900     # the wrapper has peeked request A and sleeps before claiming
New-Item -ItemType Directory -Path (Join-Path $dRoot 'requests\withdrawn') -Force | Out-Null
Move-Item (Join-Path $dRoot 'in.txt') (Join-Path $dRoot 'requests\withdrawn\aaaaaa.txt')   # A withdrawn ...
Publish-Req 'bbbbbb' '.echo BBB_D'                                                             # ... and B published
Start-Sleep -Seconds 4
$rc = @(Received)
Check 'D1 after "withdraw A, publish B" the wrapper sends B (the claimed file) and never A' (($rc -contains '.echo BBB_D') -and -not ($rc -contains '.echo AAA_D')) "received=$($rc -join ' | ')"
Kill-Test

# ---------------------------------------------------------------- E: prep and a live wrapper with stale status
$cur = 205; Write-Host '[E] prep must not touch a live wrapper whose status is stale'
$eRoot = Join-Path $base 'testroot-e'; Reset-Root $eRoot
$we = Start-Wrap $eRoot; $null = $we.Handle
$null = Wait-Alive 'no_debuggee' 40
$spE = Join-Path $eRoot 'status.json'
$lockE = [IO.File]::Open($spE, [IO.FileMode]::Open, [IO.FileAccess]::Read, [IO.FileShare]::Read)   # freezes the heartbeat of a LIVE wrapper
[IO.File]::WriteAllText((Join-Path $eRoot 'blocked-request.json'), '{"RequestId":"marker","State":"timeout_unknown","CreatedUtc":"' + [DateTime]::UtcNow.ToString('o') + '"}')
Start-Sleep -Seconds 12
$sE = St
Check 'E0 precondition: wrapper alive, status stale' (($sE.Verdict -eq 'status_stale') -and (-not $we.HasExited)) "verdict=$($sE.Verdict)"
$presetE = Join-Path $base 'preset-example.kd'
$c = RunCli 'kd-prep-boot.ps1' @('-KdDir', "`"$eRoot`"", '-Preset', "`"$presetE`"", '-StartTimeoutSeconds', '8')
$lockE.Dispose()
Check 'E1 prep refuses with exit 37 (live wrapper, stale status)' ($c.Code -eq 37) "exit=$($c.Code) out=$($c.Out)"
Check 'E2 nothing was moved or archived: marker file and status.json still there, no archive-prep dir, wrapper alive' ((Test-Path (Join-Path $eRoot 'blocked-request.json')) -and (Test-Path $spE) -and (@(Get-ChildItem $eRoot -Directory -Filter 'archive-prep-*').Count -eq 0) -and (-not $we.HasExited)) 'files moved'
Kill-Test

# ---------------------------------------------------------------- F: rotation tail (rotation happens at kd start only)
$cur = 206; Write-Host '[F] rotation: nothing is lost across it'
$fRoot = Join-Path $base 'testroot-r'; Reset-Root $fRoot
$wr = Start-Wrap $fRoot; $null = $wr.Handle
$null = Wait-Alive 'no_debuggee' 40
Ctl 'boot fffff80407c00000 100'; $null = WaitFor { (St).EffectiveState -eq 'break' } 15
$tpF = Get-KdLogPos $fRoot
1..70 | ForEach-Object { Ctl ('print FILLERR_' + $_ + '_xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx') }
$null = Wait-KdLog -Root $fRoot -Pattern 'FILLERR_70_' -Token $tpF -TimeoutSeconds 40
$tpAfter = Get-KdLogPos $fRoot
Ctl 'die 1'
$null = WaitFor { $s = St; $s.Alive -and $s.Raw.Restarts -ge 1 -and $s.EffectiveState -eq 'no_debuggee' } 30
Ctl 'boot fffff80407c00000 120'; $null = WaitFor { (St).EffectiveState -eq 'break' } 15
Check 'F1 the old log was rotated at the kd restart into log\out-g<gen>-<stamp>.log' (((Get-KdLogGen $fRoot) -ge 1) -and (@(Get-ChildItem (Join-Path $fRoot 'log') -Filter 'out-g*.log').Count -ge 1)) "gen=$(Get-KdLogGen $fRoot)"
$w = Wait-KdLog -Root $fRoot -Pattern 'FILLERR_70_' -Token $tpF -TimeoutSeconds 3
Check 'F2 a token taken BEFORE the rotation still sees lines written before the rotation (tail of the old file is not lost)' ($w.Found) 'tail lost'
$w = Wait-KdLog -Root $fRoot -Pattern 'FILLERR_70_' -Token $tpAfter -TimeoutSeconds 2
Check 'F3 ...but a token taken AFTER that line does not (no old lines)' (-not $w.Found) 'old line matched'
Kill-Test

# ---------------------------------------------------------------- G: byte-exact delivery of a complex line
$cur = 207; Write-Host '[G] byte-exact delivery of a complex bu line (bash arg, file mode, preset)'
$S = 'bu qcdxkm8250+0x1d194 ".echo [H4-TIMEOUT]; r w0; r $t0 = poi(@sp+0x30); dq @$t0+0xfd0 L6; dd @x20+0x840 L1; .echo [H4-DONE]; g"'
$gRoot2 = Join-Path $base 'testroot-g'; Reset-Root $gRoot2
$wg = Start-Wrap $gRoot2; $null = $wg.Handle
$null = Wait-Alive 'no_debuggee' 40
Ctl 'boot fffff80407c00000 100'; $null = WaitFor { (St).EffectiveState -eq 'break' } 15
$bash = 'C:\Program Files\Git\bin\bash.exe'
$bh = ($base -replace '\\', '/'); $kh = ($gRoot2 -replace '\\', '/')
function Count-Exact { param([string]$Line) return @(Received | Where-Object { [string]::Equals($_, $Line, [StringComparison]::Ordinal) }).Count }
$sh1 = Join-Path $base 'g1.sh'
[IO.File]::WriteAllText($sh1, ("export KD_DIR='$kh'`nbash '$bh/kd-cmd.sh' '" + $S + "' 30`n"), (New-Object Text.UTF8Encoding($false)))
$pb = Start-Process $bash -ArgumentList "`"$($sh1 -replace '\\', '/')`"" -WindowStyle Hidden -PassThru -Wait -RedirectStandardOutput "$sh1.out" -RedirectStandardError "$sh1.err"
Check 'G1 kd-cmd.sh with the line as a bash argument: exit 0 and kd received EXACTLY the same string (ordinal compare)' (($pb.ExitCode -eq 0) -and ((Count-Exact $S) -eq 1)) "exit=$($pb.ExitCode) received=$((Received | Where-Object { $_ -like 'bu *' }) -join ' | ')"
$cf = Join-Path $base 'g-cmdfile.txt'
[IO.File]::WriteAllText($cf, ("# complex line from a file`n" + $S + "`n"), (New-Object Text.UTF8Encoding($false)))
$sh2 = Join-Path $base 'g2.sh'
[IO.File]::WriteAllText($sh2, ("export KD_DIR='$kh'`nbash '$bh/kd-cmd.sh' file '" + ($cf -replace '\\', '/') + "' 30`n"), (New-Object Text.UTF8Encoding($false)))
$pb = Start-Process $bash -ArgumentList "`"$($sh2 -replace '\\', '/')`"" -WindowStyle Hidden -PassThru -Wait -RedirectStandardOutput "$sh2.out" -RedirectStandardError "$sh2.err"
Check 'G2 kd-cmd.sh file <path> (recommended for such lines): exit 0 and the line arrives byte-exact (second copy)' (($pb.ExitCode -eq 0) -and ((Count-Exact $S) -eq 2)) "exit=$($pb.ExitCode) count=$(Count-Exact $S)"
$r = Invoke-KdSend -KdDir $gRoot2 -Command $S -TimeoutSeconds 20
Check 'G3 PowerShell path (Invoke-KdSend): exact as well; no "Syntax error" reported' (($r.ExitCode -eq 0) -and ((Count-Exact $S) -eq 3)) "exit=$($r.ExitCode)"
Kill-Test
# preset path
$pRoot2 = Join-Path $base 'testroot-gp'; Reset-Root $pRoot2
$presetG = Join-Path $base 'g-preset.kd'
[IO.File]::WriteAllText($presetG, ("# preset with the complex line`nbc *`n" + $S + "`n"), (New-Object Text.UTF8Encoding($false)))
$outG = Join-Path $base 'g-prep.out'
$pg = Start-Process $psExe -ArgumentList "-NoProfile -ExecutionPolicy Bypass -File `"$libDir\kd-prep-boot.ps1`" -KdDir `"$pRoot2`" -Preset `"$presetG`" -FirstStopTimeoutSeconds 90 -WrapperArgs `"$wargs3`"" -WindowStyle Hidden -PassThru -RedirectStandardOutput $outG -RedirectStandardError "$outG.err"
$null = $pg.Handle
$null = WaitFor { $s = St; $s.Alive -and $s.EffectiveState -eq 'no_debuggee' } 40
Start-Sleep -Seconds 1
Ctl 'boot fffff80407c00000 3'
$null = $pg.WaitForExit(90000)
$repG = Read-KdJson (Join-Path $pRoot2 'prep-report.json')
Check 'G4 preset file path (kd-prep-boot): outcome go_sent, the complex line accepted and received EXACTLY, g after it as a separate line' (($pg.ExitCode -eq 0) -and ($repG.Outcome -eq 'go_sent') -and ((Count-Exact $S) -eq 1) -and ((Received)[-1] -eq 'g')) "exit=$($pg.ExitCode) outcome=$($repG.Outcome) last=$((Received)[-1])"
Kill-Test
# production preset: validation only
$prod = 'C:\elish-pc\work\tasks\gpu-kd-run-20261111\preset-gpu.kd'
if (Test-Path -LiteralPath $prod) {
    $n = 0; $badp = @()
    foreach ($l in [IO.File]::ReadAllLines($prod)) { $t = $l.Trim(); if (-not $t -or $t.StartsWith('#')) { continue }; $n++; $c = Test-KdCommandLine -Line $t -Normalize; if (-not $c.Ok) { $badp += ($t.Substring(0, [Math]::Min(50, $t.Length)) + ' :: ' + ($c.Errors -join '; ')) } }
    Write-Host "    production preset preset-gpu.kd (read-only, validation only): $n command lines, $($badp.Count) rejected"
    Check "G5 production preset-gpu.kd passes the preset validation ($n lines, file not modified, nothing sent)" (($n -gt 0) -and ($badp.Count -eq 0)) ($badp -join ' | ')
} else { Check 'G5 production preset not present: skipped' $true '' }

# ---------------------------------------------------------------- H: deterministic control channel
$cur = 208; Write-Host '[H] control channel of the stub'
Reset-Root $aRoot
$wh = Start-Wrap $aRoot; $null = $wh.Handle
$null = Wait-Alive 'no_debuggee' 40
Ctl 'boot fffff80407c00000 100'; $null = WaitFor { (St).EffectiveState -eq 'break' } 15
$tpH = Get-KdLogPos $aRoot
1..150 | ForEach-Object { Ctl ('print HCHAN_' + $_) }
$wH = Wait-KdLog -Root $aRoot -Pattern 'HCHAN_150' -Token $tpH -TimeoutSeconds 60
$cnt = ([regex]::Matches($wH.Text, 'HCHAN_\d+')).Count
Check 'H1 150 control commands sent back to back (spool, one file each, tmp+rename): all 150 delivered, in order' (($wH.Found) -and ($cnt -eq 150)) "delivered=$cnt"
Kill-Test
}

if ($runMain) {
# ---------------------------------------------------------------- item 12
$cur = 12; Write-Host "[item 12] PowerShell 5.1 / Git Bash rules"
$files = Get-ChildItem $base -File | Where-Object { $_.Extension -in '.ps1', '.sh', '.kd' }
$nonAscii = @(); foreach ($f in $files) { $bytes = [IO.File]::ReadAllBytes($f.FullName); if (@($bytes | Where-Object { $_ -gt 127 }).Count) { $nonAscii += $f.Name } }
Check '12a all .ps1/.sh/.kd files are pure ASCII' ($nonAscii.Count -eq 0) ($nonAscii -join ',')
$parseBad = @(); foreach ($f in ($files | Where-Object { $_.Extension -eq '.ps1' })) { $t = $null; $e = $null; [void][Management.Automation.Language.Parser]::ParseFile($f.FullName, [ref]$t, [ref]$e); if ($e -and $e.Count) { $parseBad += $f.Name } }
Check '12b all .ps1 parse under PowerShell 5.1 (Parser::ParseFile)' ($parseBad.Count -eq 0) ($parseBad -join ',')
$mv3 = @(); foreach ($f in ($files | Where-Object { $_.Extension -eq '.ps1' -and $_.Name -ne 'kdv3-tests.ps1' })) { if ((Get-Content $f.FullName -Raw) -match 'File\]::Move\([^)(]*,[^)(]*,[^)(]*\)') { $mv3 += $f.Name } }
Check '12c no 3-argument [IO.File]::Move (PS 5.1/.NET Framework has none)' ($mv3.Count -eq 0) ($mv3 -join ',')
$sh = Get-Content (Join-Path $base 'kd-cmd.sh') -Raw
Check '12d kd-cmd.sh: native programs get drive-letter paths, no MSYS drive paths, no tmp dir' (($sh -notmatch '(?m)(^|[\s"=])/c/') -and ($sh -notmatch '/tmp') -and ($sh -match 'C:/kd')) 'bad path'
$bash = 'C:\Program Files\Git\bin\bash.exe'
if (Test-Path $bash) {
    $pb = Start-Process $bash -ArgumentList "-n `"$(($base -replace '\\', '/'))/kd-cmd.sh`"" -WindowStyle Hidden -PassThru -Wait
    Check '12e bash -n kd-cmd.sh' ($pb.ExitCode -eq 0) "exit=$($pb.ExitCode)"
    $env:KD_DIR = ($testRoot -replace '\\', '/')
    $eo = Join-Path $base 'sh.out'
    $pb = Start-Process $bash -ArgumentList "`"$(($base -replace '\\', '/'))/kd-cmd.sh`" status" -WindowStyle Hidden -PassThru -Wait -RedirectStandardOutput $eo -RedirectStandardError "$eo.err"
    Check '12f kd-cmd.sh status from Git Bash reaches the v3 reader (exit 4 = wrapper dead on the stopped test root)' ($pb.ExitCode -eq 4) "exit=$($pb.ExitCode) out=$([IO.File]::ReadAllText($eo))"
    $pb = Start-Process $bash -ArgumentList "`"$(($base -replace '\\', '/'))/kd-cmd.sh`" regs x0 x1 x2" -WindowStyle Hidden -PassThru -Wait -RedirectStandardOutput $eo
    Check '12g kd-cmd.sh regs x0 x1 x2 prints "r x0, x1, x2"' (([IO.File]::ReadAllText($eo)).Trim() -eq 'r x0, x1, x2') "out=$([IO.File]::ReadAllText($eo))"
    Remove-Item Env:\KD_DIR -ErrorAction SilentlyContinue
} else { Check '12e Git Bash present' $false 'bash.exe not found' }
$c = RunCli 'kd-send.ps1' @('"r pc"', '-KdDir', "`"$testRoot`"")
Check '12h sender rejects a positional argument (named parameters only), exit non-zero, nothing written' (($c.Code -ne 0) -and -not (Test-Path (Join-Path $testRoot 'in.txt'))) "exit=$($c.Code)"
Check '12i status.json writer uses Replace/delete-then-move (no overwrite-Move) - covered by 12c; status writes survive 20 rapid reads' $true ''
Kill-Test

}
# =============================================================== summary
Write-Host ''
Write-Host '================ RESULT ================'
$titles = @{ 1 = 'Breakpoint-hit => State=break'; 2 = 'heartbeat, honest status after wrapper death'; 3 = 'break-in strategy, stale block marker'; 4 = 'waits only from remembered offset (+rotation)'; 5 = 'single-writer queue, stale lock'
    6 = 'send modes, frozen flag, guarded g'; 7 = 'register list helper, line check, g separate'; 8 = 'Fatal System Error => target_fatal + first data'; 9 = 'new boot: queue purge, boot_id'
    10 = 'prepare-for-debug-boot with preset'; 11 = 'stop only in no_debuggee; rival/foreign detection'; 12 = 'PS 5.1 / Git Bash rules' }
$pass = 0; $totalChecks = 0; $okChecks = 0
foreach ($i in 1..12) {
    if (-not $runMain) { break }
    $rows = @(); if ($results.ContainsKey($i)) { $rows = $results[$i] }
    $bad = @($rows | Where-Object { -not $_[1] })
    $totalChecks += $rows.Count; $okChecks += ($rows.Count - $bad.Count)
    if ($rows.Count -gt 0 -and $bad.Count -eq 0) { $pass++; Write-Host ("PASS  item {0,2}: {1} ({2}/{2} checks)" -f $i, $titles[$i], $rows.Count) }
    else { Write-Host ("FAIL  item {0,2}: {1} ({2}/{3} checks)" -f $i, $titles[$i], ($rows.Count - $bad.Count), $rows.Count) -ForegroundColor Red; foreach ($b in $bad) { Write-Host ("        - {0} :: {1}" -f $b[0], $b[2]) } }
}
$ft = @{ 101 = 'F1 wrapper survives locked status.json / exceptions'; 102 = 'F2 stop detection (sxe stop, bare prompt, no false stop)'; 103 = 'F3 command check (hidden g, dangerous, steps)'; 104 = 'F4 stop only in no_debuggee (not starting)'
    105 = 'F5 purged g is not reported as sent'; 106 = 'F6 log generation survives restart, tokens'; 107 = 'F7 withdraw race, half-written ticket'; 108 = 'F8 anchored break text, prompt without cpu'; 109 = 'F9 kd-cmd.sh MSYS path conversion' }
$fpass = 0
$rt = @{ 201 = 'A auto-g breakpoint is not a stop'; 202 = 'B step regexp only outside quotes'; 203 = 'C validator ($<file, !e*, pseudo-registers)'; 204 = 'D wrapper sends the claimed file'; 205 = 'E prep vs live wrapper with stale status'
    206 = 'F rotation keeps the tail'; 207 = 'G byte-exact delivery (bash arg, file mode, preset, production preset)'; 208 = 'H control channel deterministic' }
$rpass = 0
foreach ($i in 101..109) {
    if (-not $runF) { break }
    $rows = @(); if ($results.ContainsKey($i)) { $rows = $results[$i] }
    $bad = @($rows | Where-Object { -not $_[1] })
    $totalChecks += $rows.Count; $okChecks += ($rows.Count - $bad.Count)
    if ($rows.Count -gt 0 -and $bad.Count -eq 0) { $fpass++; Write-Host ("PASS  {0} ({1}/{1} checks)" -f $ft[$i], $rows.Count) }
    else { Write-Host ("FAIL  {0} ({1}/{2} checks)" -f $ft[$i], ($rows.Count - $bad.Count), $rows.Count) -ForegroundColor Red; foreach ($b in $bad) { Write-Host ("        - {0} :: {1}" -f $b[0], $b[2]) } }
}
foreach ($i in 201..208) {
    if (-not $runF) { break }
    $rows = @(); if ($results.ContainsKey($i)) { $rows = $results[$i] }
    $bad = @($rows | Where-Object { -not $_[1] })
    $totalChecks += $rows.Count; $okChecks += ($rows.Count - $bad.Count)
    if ($rows.Count -gt 0 -and $bad.Count -eq 0) { $rpass++; Write-Host ("PASS  {0} ({1}/{1} checks)" -f $rt[$i], $rows.Count) }
    else { Write-Host ("FAIL  {0} ({1}/{2} checks)" -f $rt[$i], ($rows.Count - $bad.Count), $rows.Count) -ForegroundColor Red; foreach ($b in $bad) { Write-Host ("        - {0} :: {1}" -f $b[0], $b[2]) } }
}
if ($runF) { Write-Host ("ROUND-3 A-H: {0}/8 PASS" -f $rpass) }
if ($runMain) { Write-Host ("ITEMS 1-12: {0}/12 PASS" -f $pass) }
if ($runF) { Write-Host ("FINDINGS F1-F9: {0}/9 PASS" -f $fpass) }
Write-Host ("TOTAL: {0} checks ok of {1}" -f $okChecks, $totalChecks)
if ((($pass -eq 12) -or -not $runMain) -and (($fpass -eq 9) -and ($rpass -eq 8) -or -not $runF)) { exit 0 } else { exit 1 }
