param([Parameter(Mandatory=$true)][string]$Tag,[Parameter(Mandatory=$true)][ValidatePattern('^\d+:\d+:\d+$')][string]$Since,[ValidateRange(15,900)][int]$Seconds=420)
$ErrorActionPreference='Stop'
$KdDir='C:\kd'
. (Join-Path $PSScriptRoot '../../../tools/kd-v3/kdv3-lib.ps1')
$status=Get-KdStatus $KdDir
$report=Get-Content (Join-Path $KdDir 'prep-report.json') -Raw | ConvertFrom-Json
if(-not $status.Alive -or $status.EffectiveState -notin @('running','break') -or $report.BootId -ne $status.BootId -or $report.Outcome -ne 'ready_no_go' -or $report.Accepted -ne 28 -or $report.Rejected -ne 0 -or $report.PresetSha1 -ne (Get-FileHash (Join-Path $PSScriptRoot 'preset-fwt3.kd') -Algorithm SHA1).Hash -or (Test-Path (Join-Path $KdDir 'blocked-request.json'))){throw 'Running session gates failed'}
$token=$Since
'OBSERVING_EXISTING_BOOT_NO_GO_SENT'
$deadline = [DateTime]::UtcNow.AddSeconds($Seconds)
$marker = '(?m)^\s*(?:(?:\d+:\s*)?kd>\s*)?\[(HFI-TMO-STOP|SMMU-FLT-STOP)\]\s*$'
$trace = ''
$printed = 0
$strays = 0
while ([DateTime]::UtcNow -lt $deadline) {
    $read = Read-KdLogFrom -Root $KdDir -Token $token
    if ($read.Rotated) { throw 'KD log rotated during this boot' }
    $trace += $read.Text
    $token = $read.Token
    $live = Get-KdStatus $KdDir
    if (-not $live.Alive -or $live.BootId -ne $status.BootId -or $live.EffectiveState -eq 'target_fatal') {
        throw "KD session left this boot: $($live.EffectiveState)"
    }
    $events = [regex]::Matches($trace, '(?m)^\s*(?:\d+:\s*kd>\s*)?\[(QCDX-ENTRY|POLL-OK|H-OBS|VOTE-D|CP-ERR|SMMU-FLT-STOP|HFI-TMO-STOP)\]\s*$')
    for (; $printed -lt $events.Count; $printed++) { $events[$printed].Groups[1].Value }
    if ($live.EffectiveState -eq 'break') {
        $hit = [regex]::Match($trace, $marker)
        if ($hit.Success) {
            $event = if ($hit.Groups[1].Value -eq 'HFI-TMO-STOP') { 'HFI' } else { 'SMMU' }
            $breakpoint = if ($event -eq 'HFI') { 14 } else { 12 }
            & (Join-Path $PSScriptRoot 'capture-fwt3.ps1') -Event $event -Tag $Tag -KdDir $KdDir
            $clear = Invoke-KdSend -KdDir $KdDir -Command "bc 12; bc 14" -TimeoutSeconds 8
            if ($clear.ExitCode -ne 0 -or $clear.BootId -ne $status.BootId) { throw 'Breakpoint clear failed' }
            $go = Invoke-KdSend -KdDir $KdDir -Continue -TimeoutSeconds 10
            if ($go.ExitCode -ne 3 -or $go.BootId -ne $status.BootId) { throw 'Resume after capture failed' }
            "OBSERVE_DONE Event=$event"
            exit 0
        }
        $known = [regex]::Matches($trace, '(?m)^Break instruction exception[^\r\n]*\r?\n(?:qci2c8250\+0x3f68|Wdf01000!FxPoxInterface::InitializeComponents\+0xc4):')
        if ($known.Count -gt $strays -and -not (Test-Path -LiteralPath (Join-Path $KdDir 'blocked-request.json'))) {
            $tail = $trace.Substring($known[$known.Count-1].Index)
            if ($tail -notmatch '(?m)^Breakpoint [0-9]+ hit') {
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


