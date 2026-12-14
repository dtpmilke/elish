param(
    [Parameter(Mandatory)][ValidateSet('192.0.2.1','192.0.2.1','192.0.2.1')][string]$Address,
    [ValidatePattern('^[a-z0-9-]{1,32}$')][string]$RunTag
)
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $false
$root = (Resolve-Path (Join-Path $PSScriptRoot '../../..')).Path
$runDir = if ($RunTag) { Join-Path $PSScriptRoot "kd-$RunTag" } else { $PSScriptRoot }
$kd = (Resolve-Path (Join-Path $runDir 'kd-session')).Path
$remote = Join-Path $root 'tools/remote-ps.ps1'
$statePath = Join-Path $kd 'status.json'

$preflight = @(powershell -NoProfile -File $remote -ScriptPath (Join-Path $PSScriptRoot 'read-debug-bcd.ps1') -Address $Address)
$preflight | Set-Content -LiteralPath (Join-Path $runDir 'bcd-before-normal.log') -Encoding UTF8
if (!($preflight -match '^BCD_READ_DONE$') -or !($preflight -match '^\s*WPR is not recording\s*$') -or
    !($preflight -match '^default\s+\{596fbf81-f006-11ee-9d5e-82c6af99b68e\}\s*$') -or
    $preflight -match '^bootsequence\s|^\s*(Speed|Notepad|setup|msiexec)\s+\d+') {
    throw 'Normal restart preflight failed'
}

$original = Get-Content -LiteralPath $statePath -Raw | ConvertFrom-Json
if ($original.State -ne 'running') { throw "Unexpected KD state $($original.State)" }
$send = Join-Path $root 'tools/kd-v3/kd-send.ps1'
powershell -NoProfile -File (Join-Path $root 'tools/kd-v3/kd-break.ps1') -KdDir $kd -TimeoutSeconds 25 |
    Set-Content -LiteralPath (Join-Path $runDir 'kd-final-break.log')
if ($LASTEXITCODE -ne 0) { throw 'Final break was not confirmed' }
try {
    $raw = @(powershell -NoProfile -File $send -KdDir $kd -Command 'bl' -Force -TimeoutSeconds 20)
    $raw | Set-Content -LiteralPath (Join-Path $runDir 'kd-final-bl.log')
    if ($LASTEXITCODE -ne 0) { throw 'Could not verify breakpoints' }
    $json = ($raw | Where-Object { $_ -notmatch '^\s*WARNING:' }) -join "`n"
    $payload = $json | ConvertFrom-Json
    $slots = if ($RunTag) { 16,17,18 } else { 16,17 }
    $addresses = @{ 16='0x190a4'; 17='0x299fd0'; 18='0x1cd34' }
    foreach ($slot in $slots) {
        $slotPattern = "(?m)^\s*(?:\d+:\s*kd>\s*)?$slot\s"
        if ($payload.Output -match $slotPattern) {
            $observerOffset = $addresses[$slot]
            if ($payload.Output -notmatch ($slotPattern + "[^\r\n]*qcdxkm8250\+$observerOffset")) { throw "Slot $slot is not owned by this run" }
            powershell -NoProfile -File $send -KdDir $kd -Command "bc $slot" -Force -TimeoutSeconds 15 |
                Add-Content -LiteralPath (Join-Path $runDir 'kd-final-bl.log')
            if ($LASTEXITCODE -ne 0) { throw "Could not clear slot $slot" }
        }
    }
    'KD_OBSERVERS_RETIRED'
} finally {
    $held = Get-Content -LiteralPath $statePath -Raw | ConvertFrom-Json
    if ($held.State -eq 'break' -and $held.BootId -eq $original.BootId) {
        powershell -NoProfile -File $send -KdDir $kd -Continue -TimeoutSeconds 20 |
            Set-Content -LiteralPath (Join-Path $runDir 'kd-final-continue.log')
    }
}
$live = Get-Content -LiteralPath $statePath -Raw | ConvertFrom-Json
if ($live.State -ne 'running') { throw 'KD target did not continue' }

& (Join-Path $root 'work/tasks/gpu-nfsu-plan-20261125/reboot-bdfsid.ps1') -Address $Address |
    Tee-Object -FilePath (Join-Path $runDir 'boot-normal.log')

$normal = @(powershell -NoProfile -File $remote -ScriptPath (Join-Path $PSScriptRoot 'read-debug-state.ps1') -Address $Address)
$normal | Tee-Object -FilePath (Join-Path $runDir 'normal-target-state.log')
if ($LASTEXITCODE -ne 0 -or !($normal -match '^KERNEL_DEBUGGER_ENABLED=False KERNEL_DEBUGGER_NOT_PRESENT=True ')) {
    throw 'Normal Windows boot did not verify'
}
$readback = Join-Path $root 'work/tasks/gpu-swarm-20261204/system-cache-live-20261204/run.ps1'
$line = & $readback -Step Read -Address $Address | Where-Object {$_ -like 'STATE=*'} | Select-Object -First 1
if (!$line) { throw 'Could not verify p2j after the normal boot' }
$line.Substring(6) | Set-Content -LiteralPath (Join-Path $runDir 'normal-p2j-state.json') -Encoding UTF8
$verified = $line.Substring(6) | ConvertFrom-Json
if ($verified.Target.Value -ne 1) { throw 'System Cache no longer matches the expected baseline' }

$state = Get-Content -LiteralPath $statePath -Raw | ConvertFrom-Json
if ($state.State -eq 'no_debuggee') {
    Set-Content -LiteralPath (Join-Path $kd 'stop') -Value 'x' -Encoding ASCII
    'KD_STOP_REQUESTED_NO_DEBUGGEE'
} else {
    "KD_WRAPPER_LEFT_ALONE STATE=$($state.State)"
}
