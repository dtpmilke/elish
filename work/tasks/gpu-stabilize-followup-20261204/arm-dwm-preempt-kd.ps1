param(
    [Parameter(Mandatory)][ValidatePattern('^C:/Games/elish-context-control-[0-9a-f]{32}/start-probe$')][string]$Gate,
    [Parameter(Mandatory)][ValidateSet('192.0.2.1','192.0.2.1','192.0.2.1')][string]$Address,
    [ValidatePattern('^[a-z0-9-]{1,32}$')][string]$RunTag = 'dwm-preempt',
    [switch]$RetryOwnedPreempt,
    [switch]$IncludeProgress,
    [switch]$IncludeQdi,
    [switch]$HoldForSave
)
$ErrorActionPreference = 'Stop'
if ($HoldForSave -and (!$IncludeProgress -or !$IncludeQdi -or $RunTag -notmatch '^dwm-save-[a-z0-9-]+$')) {
    throw 'SAVE hold requires the dedicated progress and QDI run'
}
$PSNativeCommandUseErrorActionPreference = $false
$root = (Resolve-Path (Join-Path $PSScriptRoot '../../..')).Path
$run = Join-Path $PSScriptRoot "kd-$RunTag"
$kd = Join-Path $run 'kd-session'
$boot = Get-Content -LiteralPath (Join-Path $kd 'status.json') -Raw | ConvertFrom-Json
if ($boot.State -ne 'running') { throw 'Need a proven debug target in running state' }
if ($HoldForSave) {
    $ready = Get-Content -LiteralPath (Join-Path $run 'save-consumer-ready.json') -Raw | ConvertFrom-Json
    if ($ready.BootId -ne $boot.BootId -or ([DateTime]::UtcNow - ([DateTime]$ready.Utc).ToUniversalTime()).TotalSeconds -gt 12 -or
        !(Get-Process -Id $ready.Pid -ErrorAction SilentlyContinue)) { throw 'Start the dedicated SAVE consumer before arming' }
}
$sender = Join-Path $root 'tools/kd-v3/kd-send.ps1'

function Send-DebugCommand([string]$Command, [string]$Name) {
    $commandFile = Join-Path $run "$Name.command.txt"
    [IO.File]::WriteAllText($commandFile, $Command + [Environment]::NewLine, [Text.Encoding]::ASCII)
    $raw = @(powershell -NoProfile -File $sender -KdDir $kd -CommandFile $commandFile -Force -TimeoutSeconds 20)
    $code = $LASTEXITCODE
    $raw | Set-Content -LiteralPath (Join-Path $run "$Name.log")
    if ($code -ne 0) { throw "KD did not acknowledge $Name ($code)" }
    $json = ($raw | Where-Object {$_ -notmatch '^\s*WARNING:'}) -join "`n"
    return ($json | ConvertFrom-Json).Output
}

powershell -NoProfile -File (Join-Path $root 'tools/kd-v3/kd-break.ps1') -KdDir $kd -TimeoutSeconds 22 |
    Set-Content -LiteralPath (Join-Path $run 'arm-break.log')
if ($LASTEXITCODE -ne 0) { throw 'Fresh KD break was not confirmed' }
try {
    $list = Send-DebugCommand 'n 16; bl' 'arm-breakpoints-before'
    $prompt = '(?m)^\s*(?:\d+:\s*kd>\s*)?'
    if ($list -match ($prompt + '(16|17)\s')) { throw 'CP or reset slot already in use' }
    if ($list -match ($prompt + '18\s')) {
        $prior = Join-Path $run 'arm-preempt.log'
        if (!$RetryOwnedPreempt -or $list -notmatch 'qcdxkm8250\+0x1cd34' -or
            !(Select-String -LiteralPath $prior -SimpleMatch '[ELISH-P2J-PREEMPT-ARMED]' -Quiet)) {
            throw 'Preempt slot already in use'
        }
        $remaining = Send-DebugCommand 'bc18; bl' 'clear-owned-preempt'
        if ($remaining -match ($prompt + '18\s')) { throw 'Preempt slot could not be retired' }
    }
    $preemptFile = if ($IncludeQdi) {
        if ($HoldForSave) { 'observe-preempt-qdi-wrap-hold.kd' }
        else {
            if (!$IncludeProgress) { throw 'QDI preset requires the progress snapshot' }
            'observe-preempt-qdi.kd'
        }
    } elseif ($IncludeProgress) { 'observe-preempt-progress.kd' } else { 'observe-preempt.kd' }
    $targets = @(
        @{ File=$preemptFile; Name='arm-preempt'; Marker='PREEMPT-ARMED'; Number=18; Address='1cd34' },
        @{ File='observe-cp.kd'; Name='arm-cp'; Marker='CP-ARMED'; Number=16; Address='190a4' },
        @{ File='observe-reset.kd'; Name='arm-reset'; Marker='RESET-ARMED'; Number=17; Address='299fd0' }
    )
    foreach ($target in $targets) {
        if ($HoldForSave -and $target.Number -eq 16) { continue }
        $command = (Get-Content -LiteralPath (Join-Path $PSScriptRoot $target.File) -Raw).Trim()
        if ($HoldForSave -and $target.Number -eq 18) {
            $expected = ((Join-Path $run 'qdi-ring.bin').Replace('\','/'))
            if (!$command.Contains(".writemem $expected ") -or (Test-Path -LiteralPath $expected)) {
                throw 'The QDI target file does not belong to this new run'
            }
        }
        $answer = Send-DebugCommand $command $target.Name
        if ($answer -notmatch ($prompt + '\[ELISH-P2J-' + $target.Marker + '\]\s*$') -or
            $answer -notmatch ($prompt + $target.Number + '\s') -or
            $answer -notmatch ('qcdxkm8250\+0x' + $target.Address)) {
            throw "Runtime bytes or breakpoint check failed for $($target.Name)"
        }
    }
    'DWM_KD_OBSERVERS_ARMED'
} finally {
    $state = Get-Content -LiteralPath (Join-Path $kd 'status.json') -Raw | ConvertFrom-Json
    if ($state.State -eq 'break' -and $state.BootId -eq $boot.BootId) {
        powershell -NoProfile -File $sender -KdDir $kd -Continue -TimeoutSeconds 20 |
            Set-Content -LiteralPath (Join-Path $run 'arm-continue.log')
    }
}
$state = Get-Content -LiteralPath (Join-Path $kd 'status.json') -Raw | ConvertFrom-Json
if ($state.State -ne 'running' -or $state.BootId -ne $boot.BootId) { throw 'KD target did not continue' }

$gateScript = Join-Path $run 'open-start-gate.ps1'
$gateSource = '$ErrorActionPreference="Stop"; if ($env:COMPUTERNAME -ne "REDACTED") { throw "Unexpected host" }; '
$gateSource += "New-Item -ItemType File -Path '$Gate' | Out-Null; 'PROBE_GATE_OPEN'"
$gateSource | Set-Content -LiteralPath $gateScript -Encoding UTF8
powershell -NoProfile -File (Join-Path $root 'tools/remote-ps.ps1') -ScriptPath $gateScript -Address $Address
if ($LASTEXITCODE -ne 0) { throw 'Could not open the approved DWM probe gate' }

