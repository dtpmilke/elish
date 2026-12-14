$ErrorActionPreference='Stop'
. (Join-Path $PSScriptRoot 'initial-stop-proof.ps1')
function New-State([string]$State) {
    [pscustomobject]@{ Verdict='ok'; Alive=$true; KdAlive=$true; BootId=1; WrapperPid=100; KdPid=200;
        EffectiveState=$State; Raw=[pscustomobject]@{ WrapperStartTicks=123456 } }
}
function Get-KdStatus {
    param([string]$Root)
    if($script:DelayedPolls -gt 0){$script:DelayedPolls--;return New-State 'connected'}
    return $script:Live
}
function Read-KdLogFrom { param([string]$Root,[string]$Token); return $script:Window }
function Test-Path { param([string]$LiteralPath); return $script:Blocked }
function Invoke-KdSend {
    param([string]$KdDir,[string]$Command,[switch]$Force,[int]$TimeoutSeconds,[int]$LockWaitSeconds)
    $script:Sends++
    if (-not $Force -or $Command -notmatch '^\.echo (__KD_INITIAL_STOP_[a-f0-9]{32}__)$') { throw 'Unexpected command or missing force' }
    $nonce=$Matches[1]
    $result=[pscustomobject]@{ ExitCode=0; Consumed=$true; Ack='fresh-ack'; BootId=1; Output=$nonce }
    $script:Live=New-State 'break'
    switch ($script:ProbeMode) {
        'bareprompt' { $result.Output="kd> $nonce" }
        'repeatedprompt' { $result.Output="kd> kd> $nonce" }
        'mixedprompt' { $result.Output="0: kd> kd> 7: kd> $nonce`r`n" }
        'delayedprompt' { $result.Output="kd> kd> $nonce"; $script:DelayedPolls=4 }
        'commandecho' { $result.Output=">>> .echo $nonce" }
        'prefixgarbage' { $result.Output="noise kd> $nonce" }
        'suffixgarbage' { $result.Output="$nonce extra" }
        'wrongprompt' { $result.Output="notkd> $nonce" }
        'timeout' { $result.ExitCode=2; $result.Ack=$null }
        'wrongboot' { $result.BootId=2; $script:Live.BootId=2 }
        'wrongnonce' { $result.Output='echo was only queued' }
        'notconsumed' { $result.Consumed=$false }
        'noprompt' { $script:Live.EffectiveState='connected' }
        'fatalafter' { $script:Live.EffectiveState='target_fatal' }
        'staleafter' { $script:Live.Verdict='status_stale'; $script:Live.Alive=$false }
    }
    return $result
}
$cases=@(
    @{ Name='confirmed_break'; State='break'; Ok=$true; Sends=0 },
    @{ Name='connected_nonce_fix'; State='connected'; Ok=$true; Sends=1 },
    @{ Name='connected_crlf'; State='connected'; Change='crlf'; Ok=$true; Sends=1 },
    @{ Name='connected_crlf_symbol_bare'; State='connected'; Change='crlfbare'; Ok=$true; Sends=1 },
    @{ Name='probe_bare_prompt'; State='connected'; Mode='bareprompt'; Ok=$true; Sends=1 },
    @{ Name='probe_repeated_prompt'; State='connected'; Mode='repeatedprompt'; Ok=$true; Sends=1 },
    @{ Name='probe_mixed_prompt_crlf'; State='connected'; Mode='mixedprompt'; Ok=$true; Sends=1 },
    @{ Name='probe_delayed_prompt'; State='connected'; Mode='delayedprompt'; Ok=$true; Sends=1; Timeout=1000 },
    @{ Name='live_running'; State='running'; Ok=$false; Sends=0 },
    @{ Name='target_fatal'; State='target_fatal'; Ok=$false; Sends=0 },
    @{ Name='no_target'; State='no_debuggee'; Ok=$false; Sends=0 },
    @{ Name='stale'; State='connected'; Change='stale'; Ok=$false; Sends=0 },
    @{ Name='boot_changed'; State='connected'; Change='boot'; Ok=$false; Sends=0 },
    @{ Name='wrapper_changed'; State='connected'; Change='wrapper'; Ok=$false; Sends=0 },
    @{ Name='kd_changed'; State='connected'; Change='kd'; Ok=$false; Sends=0 },
    @{ Name='pid_reuse'; State='connected'; Change='ticks'; Ok=$false; Sends=0 },
    @{ Name='rotated_log'; State='connected'; Change='rotation'; Ok=$false; Sends=0 },
    @{ Name='generic_stop'; State='connected'; Change='generic'; Ok=$false; Sends=0 },
    @{ Name='no_connection'; State='connected'; Change='noconnection'; Ok=$false; Sends=0 },
    @{ Name='symbol_before_connection'; State='connected'; Change='reverseorder'; Ok=$false; Sends=0 },
    @{ Name='observed_continue'; State='connected'; Change='continue'; Ok=$false; Sends=0 },
    @{ Name='pending_request'; State='connected'; Change='blocked'; Ok=$false; Sends=0 },
    @{ Name='wrong_token'; State='connected'; Change='token'; Ok=$false; Sends=0 },
    @{ Name='untrusted_baseline'; State='connected'; Change='baseline'; Ok=$false; Sends=0 }
)
foreach($mode in @('timeout','wrongboot','wrongnonce','notconsumed','noprompt','fatalafter','staleafter','commandecho','prefixgarbage','suffixgarbage','wrongprompt')) {
    $cases+=@{ Name="probe_$mode"; State='connected'; Mode=$mode; Ok=$false; Sends=1 }
}
$results=@()
foreach($case in $cases) {
    $baseline=New-State 'no_debuggee'
    $script:Live=New-State $case.State
    $script:Window=[pscustomobject]@{ Rotated=$false; Text="Kernel Debugger connection established`nnt!DebugService2+0x8:`n" }
    $wait=[pscustomobject]@{ Found=$true; StartToken='1:20:300'; Match='nt!DebugService2' }
    $script:Blocked=$false; $script:Sends=0; $script:ProbeMode=$case.Mode; $script:DelayedPolls=0
    switch($case.Change) {
        'stale' { $script:Live.Verdict='status_stale'; $script:Live.Alive=$false }
        'boot' { $script:Live.BootId=2 }
        'wrapper' { $script:Live.WrapperPid=101 }
        'kd' { $script:Live.KdPid=201 }
        'ticks' { $script:Live.Raw.WrapperStartTicks=654321 }
        'rotation' { $script:Window.Rotated=$true }
        'generic' { $script:Window.Text="Breakpoint 1 hit`n" }
        'crlf' { $script:Window.Text="Kernel Debugger connection established.`r`nnt!DebugService2+0x8:`r`n" }
        'crlfbare' { $script:Window.Text="Kernel Debugger connection established.`r`nnt!DebugService2:`r`n" }
        'noconnection' { $script:Window.Text="nt!DebugService2+0x8:`n" }
        'reverseorder' { $script:Window.Text="nt!DebugService2+0x8:`nKernel Debugger connection established`n" }
        'continue' { $script:Window.Text+="`n>>> g`n" }
        'blocked' { $script:Blocked=$true }
        'token' { $wait.StartToken='stale-token' }
        'baseline' { $baseline.Alive=$false }
    }
    $timeout=if($case.ContainsKey('Timeout')){$case.Timeout}else{0}
    $result=Confirm-KdPrepInitialStop -Root $PSScriptRoot -Baseline $baseline -StartToken '1:20:300' -WaitResult $wait -ConfirmationTimeoutMs $timeout
    if ($result.Ok -ne $case.Ok -or $script:Sends -ne $case.Sends) { throw "FAILED $($case.Name): ok=$($result.Ok) sends=$script:Sends reason=$($result.Reason)" }
    $results+=[pscustomobject]@{ Name=$case.Name; Ok=$result.Ok; Sends=$script:Sends; Reason=$result.Reason }
}
$results | Format-Table -AutoSize
"PASS $($results.Count) cases; only the nonce echo was ever forced"
