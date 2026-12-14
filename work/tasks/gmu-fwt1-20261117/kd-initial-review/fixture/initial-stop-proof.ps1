# Initial-stop confirmation only. Dot-source after kdv3-lib.ps1.
function Test-KdPrepSameSession {
    param($Baseline, $Current)
    return ($Current.Verdict -eq 'ok' -and $Current.Alive -and $Current.KdAlive -and
        $Current.BootId -eq $Baseline.BootId -and
        $Current.WrapperPid -eq $Baseline.WrapperPid -and $Current.KdPid -eq $Baseline.KdPid -and
        $Current.Raw.WrapperStartTicks -eq $Baseline.Raw.WrapperStartTicks)
}

function Confirm-KdPrepInitialStop {
    param([string]$Root, $Baseline, [string]$StartToken, $WaitResult,
        [ValidateRange(0,10000)][int]$ConfirmationTimeoutMs = 2000)
    $answer = [ordered]@{ Ok=$false; Reason='unconfirmed'; Status=$null; Probe=$null }
    if ($Baseline.Verdict -ne 'ok' -or -not $Baseline.Alive -or -not $Baseline.KdAlive -or
        $Baseline.EffectiveState -ne 'no_debuggee' -or $Baseline.BootId -le 0 -or
        $Baseline.WrapperPid -le 0 -or $Baseline.KdPid -le 0 -or $Baseline.Raw.WrapperStartTicks -le 0) {
        $answer.Reason='untrusted_baseline'; return [pscustomobject]$answer
    }
    if (-not $WaitResult.Found -or $WaitResult.StartToken -ne $StartToken) { $answer.Reason='wrong_log_window'; return [pscustomobject]$answer }
    $window = Read-KdLogFrom -Root $Root -Token $StartToken
    if ($window.Rotated) { $answer.Reason='log_rotated'; return [pscustomobject]$answer }
    $current = Get-KdStatus $Root
    if (-not (Test-KdPrepSameSession $Baseline $current)) { $answer.Reason='session_changed_or_untrusted'; return [pscustomobject]$answer }
    if ($current.EffectiveState -notin @('break','connected')) { $answer.Reason='not_initial_stop_state'; return [pscustomobject]$answer }
    if (Test-Path -LiteralPath (Join-Path $Root 'blocked-request.json')) { $answer.Reason='unresolved_request'; return [pscustomobject]$answer }
    # Reject an observed continue/reconnect/fatal after this prep's log position.
    if ($window.Text -match '(?m)^>>>\s*(?:g|gh|gn|p|t)(?:\s|$)|^.*(?:target_fatal|Waiting to reconnect|Fatal System Error).*$') {
        $answer.Reason='execution_or_loss_in_window'; return [pscustomobject]$answer
    }
    if ($current.EffectiveState -eq 'break') {
        $answer.Ok=$true; $answer.Reason='status_break'; $answer.Status=$current
        return [pscustomobject]$answer
    }
    # The only forced command is a harmless nonce echo, never a preset or g.
    # Require the exact fresh initial-stop symbol, not a generic breakpoint hit.
    $connection = [regex]::Match($window.Text, '(?m)^Kernel Debugger connection established[^\r\n]*\r?$')
    $initialSymbol = [regex]::Match($window.Text, '(?m)^nt!DebugService2(?:\+0x[0-9a-fA-F]+)?:[ \t]*\r?$')
    if (-not $connection.Success -or -not $initialSymbol.Success -or $initialSymbol.Index -lt $connection.Index) {
        $answer.Reason='initial_symbol_missing'; return [pscustomobject]$answer
    }
    $nonce = '__KD_INITIAL_STOP_' + [Guid]::NewGuid().ToString('N') + '__'
    $probe = Invoke-KdSend -KdDir $Root -Command ('.echo '+$nonce) -Force -TimeoutSeconds 8 -LockWaitSeconds 3
    $answer.Probe=$probe
    if ($probe.ExitCode -ne 0 -or -not $probe.Consumed -or -not $probe.Ack -or
        $probe.BootId -ne $Baseline.BootId -or
        $probe.Output -notmatch ('(?m)^[ \t]*(?:(?:\d+:[ \t]*)?kd>[ \t]*)*'+[regex]::Escape($nonce)+'[ \t]*\r?$')) {
        $answer.Reason='probe_not_acknowledged'; return [pscustomobject]$answer
    }
    $deadline=[DateTime]::UtcNow.AddMilliseconds($ConfirmationTimeoutMs)
    do {
        $current=Get-KdStatus $Root
        if (-not (Test-KdPrepSameSession $Baseline $current)) { $answer.Reason='session_changed_after_probe'; return [pscustomobject]$answer }
        if ($current.EffectiveState -eq 'break') {
            $answer.Ok=$true; $answer.Reason='nonce_and_status_break'; $answer.Status=$current
            return [pscustomobject]$answer
        }
        if ($current.EffectiveState -ne 'connected') { $answer.Reason='state_changed_after_probe'; return [pscustomobject]$answer }
        if ([DateTime]::UtcNow -ge $deadline) { break }
        Start-Sleep -Milliseconds 100
    } while ($true)
    $answer.Reason='prompt_not_confirmed_after_probe'
    return [pscustomobject]$answer
}
