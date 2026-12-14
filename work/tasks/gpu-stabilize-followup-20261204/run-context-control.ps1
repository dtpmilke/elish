param(
    [Parameter(Mandatory)][ValidateSet('192.0.2.1','192.0.2.1','192.0.2.1')][string]$Address,
    [switch]$StartGate,
    [ValidateRange(1,3)][int]$DiagnosticTrials = 1,
    [switch]$MemoryTrace,
    [switch]$BoundedTrace,
    [ValidateSet('Windows','Launcher','Loader','Link','Steady')][string]$WindowControl
)
$ErrorActionPreference = 'Stop'
if ($WindowControl -and $StartGate) { throw 'The window control uses ordinary Windows without a KD gate' }
$root = (Resolve-Path (Join-Path $PSScriptRoot '../../..')).Path
$state = & (Join-Path $root 'work/tasks/gpu-swarm-20261204/system-cache-live-20261204/run.ps1') -Step Read -Address $Address |
    Where-Object { $_ -like 'STATE=*' } | Select-Object -First 1
if (!$state) { throw 'Missing driver readback' }
$state = $state.Substring(6) | ConvertFrom-Json
if ($state.Target.Value -ne 1 -or $state.Qcdx -ne '30D72E11DC727BF30CD55786F6908720338BCEA988383E924CEE0F9B446F26B6' -or
    $state.Smmu -ne '9324E50E1A5980B27134DA1C60DC4D4BD2ADD34FCA1F8F2A5073A862FD8674AD') { throw 'Unexpected baseline' }

$probeName = switch ($WindowControl) {
    'Windows' { 'context-control-window-x86.exe' }
    'Loader' { 'context-control-loader-x86.exe' }
    'Link' { 'context-control-loader-x86.exe' }
    'Steady' { 'context-control-steady-x86.exe' }
    'Launcher' { '' }
    default { 'context-control-x86.exe' }
}
$probe = if ($probeName) { Join-Path $PSScriptRoot "context-control/$probeName" }
$hash = if ($probe) { (Get-FileHash -LiteralPath $probe).Hash } else { '' }
$importProbe = if ($WindowControl -eq 'Link') { Join-Path $PSScriptRoot 'context-control/context-control-window-x86.exe' }
$importHash = if ($importProbe) { (Get-FileHash -LiteralPath $importProbe).Hash } else { '' }
$options = @('-o','StrictHostKeyChecking=yes','-o','BatchMode=yes','-o','ConnectTimeout=7','-o','HostKeyAlias=192.0.2.1',
    '-o',"UserKnownHostsFile=$root/secrets/known_hosts.elish",'-i',"$root/secrets/elish_ed25519")
$target = "user@$Address"
$token = [guid]::NewGuid().ToString('N')
$remote = "C:/Games/elish-context-control-$token"
$local = Join-Path $PSScriptRoot "context-control-measure-$token"
New-Item -ItemType Directory -Path $local | Out-Null
$payload = Join-Path $local 'record.ps1'
(Get-Content -LiteralPath (Join-Path $PSScriptRoot 'record-context-control.ps1') -Raw).Replace('__ELISH_CONTEXT_HASH__',$hash).Replace('__ELISH_IMPORT_HASH__',$importHash) |
    Set-Content -LiteralPath $payload -Encoding UTF8

function Run-Remote([string]$Body) {
    $prefix = '$ErrorActionPreference="Stop"; $ProgressPreference="SilentlyContinue"; if ($env:COMPUTERNAME -ne "REDACTED") { throw "Unexpected host" }; '
    $encoded = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($prefix + $Body))
    & ssh @options $target "powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -EncodedCommand $encoded"
    if ($LASTEXITCODE -ne 0) { throw "Remote context control failed ($LASTEXITCODE)" }
}

Run-Remote "New-Item -ItemType Directory -Path '$remote' | Out-Null"
& scp @options $payload "${target}:$remote/record.ps1"
if ($LASTEXITCODE -eq 0 -and $probe) { & scp @options $probe "${target}:$remote/context-control-x86.exe" }
if ($LASTEXITCODE -eq 0 -and $importProbe) { & scp @options $importProbe "${target}:$remote/context-control-import-x86.exe" }
if ($LASTEXITCODE -ne 0) { throw 'Could not transfer the probe files' }
"CONTEXT_MEASUREMENT_DIR=$local"
if ($StartGate) { "CONTEXT_REMOTE_GATE=$remote/start-probe" }
$log = Join-Path $local 'run.log'
$payloadHash = (Get-FileHash -LiteralPath $payload).Hash
$startOption = if ($StartGate) { " -StartGate -DiagnosticTrials $DiagnosticTrials" } else { '' }
if (!$StartGate -and $PSBoundParameters.ContainsKey('DiagnosticTrials')) { $startOption += " -DiagnosticTrials $DiagnosticTrials" }
if ($MemoryTrace) { $startOption += ' -MemoryTrace' }
if ($BoundedTrace) { $startOption += ' -BoundedTrace' }
if ($WindowControl) { $startOption += " -WindowControl $WindowControl" }
Run-Remote "if ((Get-FileHash -LiteralPath '$remote/record.ps1').Hash -ne '$payloadHash') { throw 'Probe runner hash mismatch' }; & '$remote/record.ps1'$startOption" |
    Tee-Object -FilePath $log
$artifacts = @(Select-String -LiteralPath $log -Pattern '^ARTIFACT=(gpu\.etl|(?:single-[123]|single60-1|alternate-2|windows-1|launcher-1|loader-2)\.txt) SHA256=([0-9A-F]{64}) BYTES=(\d+)$')
if (!$artifacts) { throw 'No probe artifacts' }
foreach ($entry in $artifacts) {
    $name = $entry.Matches[0].Groups[1].Value
    $expected = $entry.Matches[0].Groups[2].Value
    $file = Join-Path $local $name
    & scp @options "${target}:$remote/$name" "$file.partial"
    if ($LASTEXITCODE -ne 0 -or (Get-FileHash -LiteralPath "$file.partial").Hash -ne $expected) { throw "Hash or transfer failed for $name" }
    [IO.File]::Move("$file.partial", $file)
    "LOCAL_OK $name SHA256=$expected"
}
