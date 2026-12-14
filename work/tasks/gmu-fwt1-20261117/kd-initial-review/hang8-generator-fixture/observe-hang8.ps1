[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][ValidatePattern('^[a-zA-Z0-9][a-zA-Z0-9-]{0,39}$')][string]$Tag,
    [ValidateRange(15,900)][int]$Seconds = 240,
    [string]$KdDir = 'C:\kd',
    [string]$InitialAckFile
)
$ErrorActionPreference = 'Stop'
if ($InitialAckFile) { throw 'EARLY1 requires normal ready_no_go proof; manual path disabled' }
. (Join-Path $PSScriptRoot '../../../tools/kd-v3/kdv3-lib.ps1')
$report = Get-Content -LiteralPath (Join-Path $KdDir 'prep-report.json') -Raw | ConvertFrom-Json
$status = Get-KdStatus $KdDir
$presetHash = (Get-FileHash -Algorithm SHA1 -LiteralPath (Join-Path $PSScriptRoot 'preset-hang1.kd')).Hash
$manual = [bool]$InitialAckFile
if ($manual) {
    $acks = Get-Content -LiteralPath $InitialAckFile -Raw | ConvertFrom-Json
    $presetReady = $report.Outcome -eq 'first_stop_not_in_status' -and $report.FirstStopLine -eq 'nt!DebugService2' -and
        $status.EffectiveState -in @('break','connected') -and $acks.Count -eq 30 -and
        @($acks | Where-Object { $_.ExitCode -ne 0 -or $_.BootId -ne $status.BootId -or -not $_.Ack }).Count -eq 0 -and
        ($acks[-1].Output -join "`n") -match '\[SMMU-FLT-STOP\]'
} else {
    $presetReady = $status.EffectiveState -eq 'break' -and $report.Outcome -eq 'ready_no_go' -and
        $report.Rejected -eq 0 -and $report.Accepted -eq 30
}
if (-not $status.Alive -or -not $presetReady -or $report.BootId -ne $status.BootId -or
    $report.PresetSha1 -ne $presetHash -or (Test-Path -LiteralPath (Join-Path $KdDir 'blocked-request.json'))) {
    throw "Preset or initial stop not confirmed: manual=$manual acks=$($acks.Count) ready=$presetReady outcome=$($report.Outcome) state=$($status.EffectiveState) alive=$($status.Alive) boot=$($status.BootId)/$($report.BootId)"
}
$token = Get-KdLogPos $KdDir
$go = Invoke-KdSend -KdDir $KdDir -Continue -Force:($manual -and $status.EffectiveState -eq 'connected') -TimeoutSeconds 10
if ($go.ExitCode -ne 3 -or $go.BootId -ne $status.BootId) { throw 'Initial g was not confirmed' }
"GO_FROM_INITIAL_STOP Boot=$($status.BootId) Cursor=$token"
$deadline = [DateTime]::UtcNow.AddSeconds($Seconds)
$marker = '(?m)^\s*(?:(?:\d+:\s*)?kd>\s*)*\[(HANG-EARLY-STOP|SMMU-FLT-STOP)\]\s*$'
$trace = ''
$printed = 0
$strays = 0
$fstStrays = 0
while ([DateTime]::UtcNow -lt $deadline) {
    $read = Read-KdLogFrom -Root $KdDir -Token $token
    if ($read.Rotated) { throw 'KD log rotated during this boot' }
    $trace += $read.Text
    $token = $read.Token
    $live = Get-KdStatus $KdDir
    if (-not $live.Alive -or $live.BootId -ne $status.BootId -or $live.EffectiveState -eq 'target_fatal') {
        throw "KD session left this boot: $($live.EffectiveState)"
    }
    $events = [regex]::Matches($trace, '(?m)^\s*(?:(?:\d+:\s*)?kd>\s*)*\[(QCDX-ENTRY|POLL-OK|H-OBS|VOTE-D|CP-ERR|SMMU-FLT-STOP|HANG-EARLY-STOP)\]\s*$')
    for (; $printed -lt $events.Count; $printed++) { $events[$printed].Groups[1].Value }
    if ($live.EffectiveState -eq 'break') {
        $hit = [regex]::Match($trace, $marker)
        if ($hit.Success) {
            $event = if ($hit.Groups[1].Value -eq 'HANG-EARLY-STOP') { 'HANG' } else { 'SMMU' }
            $breakpoint = if ($event -eq 'HFI') { 14 } else { 12 }
            & (Join-Path $PSScriptRoot 'capture-hang8.ps1') -Event $event -Tag $Tag -KdDir $KdDir
            if(Test-Path -LiteralPath (Join-Path $KdDir "log/$Tag-capture-epoch.json")){
                & powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot 'native-wddm-review/driver-cp-snapshot8.ps1') -Mode Install -SourceKind $event -Tag $Tag -KdDir $KdDir
                if($LASTEXITCODE -ne 0){throw 'Driver CP observer install unresolved; HOLD, inspect bp16 and sender state'}
            } else { 'DRIVER_CP_UNAVAILABLE_NO_SOURCE_EPOCH' }
            $clear = Invoke-KdSend -KdDir $KdDir -Command "bc 12; bc 15" -TimeoutSeconds 8
            if ($clear.ExitCode -ne 0 -or $clear.BootId -ne $status.BootId) { throw 'Breakpoint clear failed' }
            $go = Invoke-KdSend -KdDir $KdDir -Continue -TimeoutSeconds 10
            if ($go.ExitCode -ne 3 -or $go.BootId -ne $status.BootId) { throw 'Resume after capture failed' }
            "OBSERVE_DONE Event=$event"
            exit 0
        }
        $fstStops = [regex]::Matches($trace, '(?m)^Break instruction exception[^\r\n]*\r?\nqcdxkm8250\+0x78d0:')
        if ($fstStops.Count -gt $fstStrays) {
            $check = Invoke-KdSend -KdDir $KdDir -Command 'bl 8; u @pc L1' -TimeoutSeconds 8
            if ($check.ExitCode -ne 0 -or $check.BootId -ne $status.BootId -or
                $check.Output -notmatch '(?m)^\s*(?:(?:\d+:\s*)?kd>\s*)*8\s+d\s+' -or
                $check.Output -notmatch 'qcdxkm8250\+0x78d0:' -or $check.Output -notmatch 'a9bd53f3\s+stp') {
                throw 'Unexpected FST stop; disabled breakpoint and original PC instruction not confirmed'
            }
            $go = Invoke-KdSend -KdDir $KdDir -Continue -TimeoutSeconds 10
            if ($go.ExitCode -ne 3 -or $go.BootId -ne $status.BootId) { throw 'FST race resume failed' }
            $fstStrays=$fstStops.Count
            "RESUMED_DISABLED_FST_RACE Count=$fstStrays"
        }
        $known = [regex]::Matches($trace, '(?m)^Break instruction exception[^\r\n]*\r?\n(?:qci2c8250\+0x3f68|Wdf01000!FxPoxInterface::InitializeComponents\+0xc4):')
        if ($known.Count -gt $strays -and -not (Test-Path -LiteralPath (Join-Path $KdDir 'blocked-request.json'))) {
            $tail = $trace.Substring($known[$known.Count-1].Index)
            if ($tail -notmatch '(?m)^Breakpoint [0-9]+ hit') {
                $current = Invoke-KdSend -KdDir $KdDir -Command 'u @pc L1' -TimeoutSeconds 8
                if ($current.ExitCode -ne 0 -or $current.BootId -ne $status.BootId -or
                    $current.Output -notmatch '(?m)^\s*(?:(?:\d+:\s*)?kd>\s*)*(?:qci2c8250\+0x3f68|Wdf01000!FxPoxInterface::InitializeComponents\+0xc4):\r?$') {
                    throw 'Unknown current stop; known stray PC not confirmed'
                }
                $strays = $known.Count
                $go = Invoke-KdSend -KdDir $KdDir -Continue -TimeoutSeconds 10
                if ($go.ExitCode -ne 3 -or $go.BootId -ne $status.BootId) { throw 'Known stray stop resume failed' }
                "RESUMED_KNOWN_STRAY Count=$strays"
            }
        }
    }
    Start-Sleep -Milliseconds 300
}
'OBSERVE_DONE Event=none'

