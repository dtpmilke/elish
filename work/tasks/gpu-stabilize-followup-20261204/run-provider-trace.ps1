param(
    [Parameter(Mandatory)][ValidateSet('192.0.2.1','192.0.2.1','192.0.2.1')][string]$Address,
    [ValidateSet('Desktop','Nfsu')][string]$Scenario = 'Desktop',
    [switch]$KdRun,
    [switch]$KdRetry,
    [switch]$KdTail,
    [ValidateSet('Windowed', 'Warp', 'Hardware11', 'FlushB')][string]$GameVariant
)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '../../..')).Path
$baseline = Join-Path $root 'work/tasks/gpu-swarm-20261204/system-cache-live-20261204/run.ps1'
$stateLine = & $baseline -Step Read -Address $Address | Where-Object { $_ -like 'STATE=*' } | Select-Object -First 1
if (!$stateLine) { throw 'No authenticated p2j baseline' }
$state = $stateLine.Substring(6) | ConvertFrom-Json
if ($state.Target.Value -ne 1 -or $state.Qcdx -ne '30D72E11DC727BF30CD55786F6908720338BCEA988383E924CEE0F9B446F26B6' -or
    $state.Smmu -ne '9324E50E1A5980B27134DA1C60DC4D4BD2ADD34FCA1F8F2A5073A862FD8674AD') {
    throw 'Unexpected driver or System Cache state'
}
$prefix = if ($Scenario -eq 'Nfsu') { 'nfsu-' } else { '' }
if ($KdRun) { $prefix = 'kd-' + $prefix }
if ($KdRetry -and !$KdRun) { throw 'KdRetry requires KdRun' }
if ($KdRetry) { $prefix = 'retry-' + $prefix }
if ($KdTail -and (!$KdRun -or $KdRetry)) { throw 'KdTail requires KdRun without KdRetry' }
if ($KdTail) { $prefix = 'tail-' + $prefix }
if ($GameVariant) {
    if ($Scenario -ne 'Nfsu' -or $KdRun) { throw 'GameVariant requires a normal Windows NFSU run' }
    $prefix = $GameVariant.ToLowerInvariant() + '-' + $prefix
}
$stateLine.Substring(6) | Set-Content -LiteralPath (Join-Path $PSScriptRoot "${prefix}live-state.json") -Encoding UTF8
$opts = @('-o','StrictHostKeyChecking=yes','-o','BatchMode=yes','-o','ConnectTimeout=7','-o','HostKeyAlias=192.0.2.1',
    '-o',"UserKnownHostsFile=$root/secrets/known_hosts.elish",'-i',"$root/secrets/elish_ed25519")
$target = "user@$Address"
$remote = "C:/Games/elish-p2j-provider-${prefix}20261204"

function Run-Remote([string]$Body) {
    $code = '$ErrorActionPreference="Stop"; $ProgressPreference="SilentlyContinue"; [Console]::OutputEncoding=[Text.Encoding]::UTF8; ' + $Body
    $encoded = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($code))
    & ssh @opts $target "powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -EncodedCommand $encoded"
    if ($LASTEXITCODE -ne 0) { throw "Remote command failed ($LASTEXITCODE)" }
}

Run-Remote "if (`$env:COMPUTERNAME -ne 'REDACTED') { throw 'Unexpected host' }; New-Item -ItemType Directory -Path '$remote' | Out-Null; 'STAGE_DIR_OK'"
& scp @opts (Join-Path $PSScriptRoot 'record-providers.ps1') "${target}:$remote/record-providers.ps1"
if ($LASTEXITCODE -ne 0) { throw 'Recorder transfer failed' }
$gamePlan = Join-Path $root 'work/tasks/gpu-nfsu-plan-20261125'
if ($Scenario -eq 'Nfsu') {
    & scp @opts (Join-Path $gamePlan 'start-nfsu-live-20261204.ps1') "${target}:$remote/start-nfsu.ps1"
} else {
    & scp @opts (Join-Path $gamePlan 'elish-REDACTED-185547-probe.ps1') "${target}:$remote/focus-probe.ps1"
}
if ($LASTEXITCODE -ne 0) { throw 'Probe transfer failed' }

$log = Join-Path $PSScriptRoot "${prefix}live-trace.log"
try { Run-Remote "& '$remote/record-providers.ps1' -Scenario $Scenario" | Tee-Object -FilePath $log }
catch { $_.Exception.Message | Add-Content -LiteralPath $log; throw }

foreach ($name in 'qcdx.etl','gpu.etl') {
    $escapedName = [regex]::Escape($name)
    $entry = Select-String -LiteralPath $log -Pattern "^ARTIFACT=$escapedName SHA256=([A-F0-9]{64}) BYTES=(\d+)$" | Select-Object -First 1
    if (!$entry) { throw "Missing hash for $name" }
    $expected = $entry.Matches[0].Groups[1].Value
    $local = Join-Path $PSScriptRoot "$prefix$name"
    $partial = "$local.partial"
    if ((Test-Path -LiteralPath $local) -or (Test-Path -LiteralPath $partial)) { throw "Existing capture: $name" }
    & scp @opts "${target}:$remote/$name" $partial
    if ($LASTEXITCODE -ne 0 -or (Get-FileHash -LiteralPath $partial).Hash -ne $expected) { throw "Copy or hash check failed for $name" }
    [IO.File]::Move($partial, $local)
    "LOCAL_OK $name SHA256=$expected"
}
