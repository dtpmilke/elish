param(
    [Parameter(Mandatory)][ValidatePattern('^dwm-save-[a-z0-9-]{1,22}$')][string]$RunTag,
    [Parameter(Mandatory)][int]$BootId,
    [ValidateRange(6,12)][int]$HoldBudgetSeconds = 8
)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '../../..')).Path
. (Join-Path $root 'tools/kd-v3/kdv3-lib.ps1')
$run = Join-Path $PSScriptRoot "kd-$RunTag"
$kd = Join-Path $run 'kd-session'
$log = Join-Path $kd 'out.log'
$statusPath = Join-Path $kd 'status.json'
$hold = $false
$timeout = [Diagnostics.Stopwatch]::StartNew()
$holdTime = $null
$retiredByCallback = $false

function Read-Status {
    $last = $null
    for ($i = 0; $i -lt 40; $i++) {
        try {
            if (Test-Path -LiteralPath $statusPath) {
                $raw = Get-Content -LiteralPath $statusPath -Raw -ErrorAction Stop
                if ($raw) { return ($raw | ConvertFrom-Json -ErrorAction Stop) }
            }
        } catch { $last = $_ }
        Start-Sleep -Milliseconds 50
    }
    if ($last) { throw $last }
    throw "KD status did not become readable: $statusPath"
}

function Check-HoldBudget([int]$NeedSeconds) {
    $state = Read-Status
    if ($state.State -ne 'break' -or $state.BootId -ne $BootId -or
        ($HoldBudgetSeconds - $holdTime.Elapsed.TotalSeconds) -lt $NeedSeconds) {
        throw 'SAVE capture exceeded its hold window or no longer owns the stopped target'
    }
}

function Resume-OwnBreak {
    $state = Read-Status
    if ($state.BootId -ne $BootId) { return }
    $resume = Invoke-KdSend -KdDir $kd -Mode ContinueIfBroken -Force -TimeoutSeconds 6 -LockWaitSeconds 1
    $resume | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path $run 'save-hold-resume-ack.json')
    if ($resume.ExitCode -ne 0) { throw 'KD needs immediate guarded continue after the SAVE capture' }
}

function Retire-OwnPreempt {
    $arm = Join-Path $run 'arm-preempt.log'
    if (!(Test-Path -LiteralPath $arm) -or !(Select-String -LiteralPath $arm -SimpleMatch '[ELISH-P2J-PREEMPT-ARMED]' -Quiet)) { return }
    if ((Read-Status).BootId -ne $BootId) { return }
    $break = Invoke-KdBreakRequest -KdDir $kd -TimeoutSeconds 12
    if ($break.ExitCode -ne 0) { throw 'Could not stop to retire the SAVE observer' }
    try {
        if ((Read-Status).BootId -ne $BootId) { return }
        $listed = Invoke-KdSend -KdDir $kd -Command 'bl' -Force -TimeoutSeconds 8 -LockWaitSeconds 1
        if ($listed.ExitCode -ne 0) { throw 'Could not verify ownership of the SAVE observer' }
        $row = '(?m)^\s*(?:\d+:\s*kd>\s*)?18\s[^\r\n]*'
        if ($listed.Output -match $row) {
            if ($listed.Output -notmatch ($row + 'qcdxkm8250\+0x1cd34')) { throw 'Slot 18 is not owned by this run' }
            $cleared = Invoke-KdSend -KdDir $kd -Command 'bc18' -Force -TimeoutSeconds 8 -LockWaitSeconds 1
            if ($cleared.ExitCode -ne 0) { throw 'Could not retire the owned SAVE observer' }
        }
    } finally { Resume-OwnBreak }
}

$initial = Read-Status
if ($initial.BootId -ne $BootId -or $initial.State -ne 'running') { throw 'The SAVE consumer needs the freshly connected running target' }
@{Pid=$PID;BootId=$BootId;Utc=[DateTime]::UtcNow.ToString('o')} |
    ConvertTo-Json -Compress | Set-Content -LiteralPath (Join-Path $run 'save-consumer-ready.json') -Encoding ASCII

try {
    while ($timeout.Elapsed.TotalSeconds -lt 54) {
        $state = Read-Status
        if ($state.BootId -ne $BootId) { throw 'KD boot changed while waiting for the SAVE sample' }
        $tail = (Get-Content -LiteralPath $log -Tail 18) -join "`n"
        if ($tail -match '(?m)^\[ELISH-P2J-SAVE-BIND-HOLD\]$') {
            $hold = $true
            $retiredByCallback = $true
            $holdTime = [Diagnostics.Stopwatch]::StartNew()
            if ($state.BreakSinceUtc) {
                $age = ([DateTime]::UtcNow - ([DateTime]$state.BreakSinceUtc).ToUniversalTime()).TotalSeconds
                if ($age -ge $HoldBudgetSeconds) { throw 'The intentional break was observed too late' }
            }
            break
        }
        if ($state.State -eq 'break' -and $tail -match '(?m)^\[ELISH-P2J-QDI-RING-BEGIN\]$' -and
            $tail -match '(?mi)^qcdxkm8250\+0x1cd34:' -and $tail -match '(?i)error|couldn.t') {
            $hold = $true
            throw 'QDI callback failed while the preempt path was stopped'
        }
        Start-Sleep -Milliseconds 120
    }
    if (!$hold) { 'FIRST_IB_SAVE_NO_ELIGIBLE_HIT'; return }
    do {
        $state = Read-Status
        if ($state.BootId -ne $BootId) { throw 'KD boot changed after the SAVE hold' }
        if ($state.State -eq 'break') { break }
        Start-Sleep -Milliseconds 100
    } while ($holdTime.Elapsed.TotalSeconds -lt 1.5)
    Check-HoldBudget 5

    $bindingFile = Join-Path $run 'first-ib-binding.json'
    $binding = @(& python -B (Join-Path $PSScriptRoot 'bind_first_ib_qdi.py') $log (Join-Path $run 'qdi-ring.bin'))
    if ($LASTEXITCODE -ne 0) { throw 'SAVE capture skipped because exact first-packet binding failed' }
    $binding | Set-Content -LiteralPath $bindingFile -Encoding UTF8
    if ((($binding -join "`n") | ConvertFrom-Json).first_ib_dwords -ne 975) {
        throw 'The first packet in this episode is not the 3900-byte DWM candidate'
    }
    & (Join-Path $PSScriptRoot 'build-first-ib-save-commands.ps1') -BindingPath $bindingFile -RunTag $RunTag

    Check-HoldBudget 5
    $command = (Get-Content -LiteralPath (Join-Path $run 'save-before.kd') -Raw).Trim()
    $before = Invoke-KdSend -KdDir $kd -Command $command -Force -AllowDanger -TimeoutSeconds 3 -LockWaitSeconds 1
    $before | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path $run 'save-before-ack.json')
    $file = Get-Item -LiteralPath (Join-Path $run 'ib1-save-before.bin') -ErrorAction SilentlyContinue
    if ($before.ExitCode -ne 0 -or !$file -or $file.Length -ne 0xb88 -or
        $before.Output -notmatch '(?m)^\[ELISH-IB1-SAVE-BEFORE-END\]\s*$') {
        throw 'SAVE before sample is incomplete'
    }

    Check-HoldBudget 2
    $cp = (Get-Content -LiteralPath (Join-Path $run 'observe-cp-save.kd') -Raw).Trim()
    $armed = Invoke-KdSend -KdDir $kd -Command $cp -Force -TimeoutSeconds 2 -LockWaitSeconds 1
    $armed | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path $run 'save-after-arm-ack.json')
    if ($armed.ExitCode -ne 0 -or $armed.Output -notmatch '(?m)^\[ELISH-P2J-CP-ARMED\]\s*$') {
        throw 'Could not verify the SAVE after observer'
    }
    'FIRST_IB_SAVE_AFTER_ARMED'
} finally {
    if ($hold) { Resume-OwnBreak }
    if (!$retiredByCallback) { Retire-OwnPreempt }
}

$afterWait = [Diagnostics.Stopwatch]::StartNew()
while ($afterWait.Elapsed.TotalSeconds -lt 15) {
    $state = Read-Status
    if ($state.BootId -ne $BootId) { break }
    if ($state.State -eq 'break') {
        Resume-OwnBreak
        break
    }
    if (Test-Path -LiteralPath (Join-Path $run 'ib1-save-after.bin')) { break }
    Start-Sleep -Milliseconds 240
}
