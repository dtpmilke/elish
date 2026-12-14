param(
    [Parameter(Mandatory)][ValidateSet('Init','Refresh','Read','A','B','R','Apply','Restore','SettingsA','SettingsB','SettingsR')][string]$Step,
    [Parameter(Mandatory)][ValidateSet('192.0.2.1','192.0.2.1','192.0.2.1')][string]$Address
)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '../../../..')).Path
$sshOpts = @('-o','StrictHostKeyChecking=yes','-o','BatchMode=yes','-o','ConnectTimeout=7','-o','HostKeyAlias=192.0.2.1',
    '-o',"UserKnownHostsFile=$root/secrets/known_hosts.elish",'-i',"$root/secrets/elish_ed25519")
$hostArg = "user@$Address"
$remote = 'C:/Games/elish-system-cache-live-20261204'

function Invoke-Remote([string]$Code) {
    $wrapped = '$ErrorActionPreference="Stop"; $ProgressPreference="SilentlyContinue"; [Console]::OutputEncoding=[Text.Encoding]::UTF8; ' + $Code
    $encoded = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($wrapped))
    $lines = @(& ssh @sshOpts $hostArg "powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -EncodedCommand $encoded")
    $code = $LASTEXITCODE
    $lines
    if ($code -ne 0) { throw "Remote command failed ($code)" }
}

function Copy-Artifact([string]$Name, [string]$ExpectedHash) {
    if ($ExpectedHash -notmatch '^[A-Fa-f0-9]{64}$') { throw "Missing SHA-256 for $Name" }
    $dest = Join-Path $PSScriptRoot $Name
    $partial = "$dest.partial"
    if ((Test-Path -LiteralPath $dest) -or (Test-Path -LiteralPath $partial)) { throw "Existing local artifact: $Name" }
    & scp @sshOpts "${hostArg}:$remote/$Name" $partial
    if ($LASTEXITCODE -ne 0 -or (Get-FileHash -LiteralPath $partial).Hash -ne $ExpectedHash) { throw "Copy/hash failure: $Name" }
    [IO.File]::Move($partial, $dest)
    "LOCAL_ARTIFACT_OK $Name SHA256=$ExpectedHash"
}

if ($Step -in 'Init','Refresh') {
    if ($Step -eq 'Init') {
        Invoke-Remote "if (`$env:COMPUTERNAME -ne 'REDACTED' -or (Get-CimInstance Win32_Processor).Architecture -ne 12) { throw 'Unexpected target' }; New-Item -ItemType Directory -Path '$remote' | Out-Null; 'STAGE_DIR_OK'"
    }
    $sources = @('state.ps1','record.ps1','settings.ps1') | ForEach-Object { Join-Path $PSScriptRoot $_ }
    & scp @sshOpts @sources "${hostArg}:$remote/"
    if ($LASTEXITCODE -ne 0) { throw 'Script transfer failed' }
    $probe = Join-Path $root 'work/tasks/gpu-nfsu-plan-20261125/elish-REDACTED-185547-probe.ps1'
    & scp @sshOpts $probe "${hostArg}:$remote/focus-probe.ps1"
    if ($LASTEXITCODE -ne 0) { throw 'Focus probe transfer failed' }
    return
}

if ($Step -eq 'Read') {
    Invoke-Remote "& '$remote/state.ps1'"
    return
}

if ($Step -in 'Apply','Restore') {
    $phase = if ($Step -eq 'Apply') { 'A' } else { 'B' }
    $state = Get-Content -LiteralPath (Join-Path $PSScriptRoot "$phase-state.json") -Raw | ConvertFrom-Json
    $needed = if ($Step -eq 'Apply') { 1 } else { 0 }
    $boot = if ($state.BootUtc -is [datetime]) { $state.BootUtc.ToUniversalTime().ToString('o') }
            else { [DateTimeOffset]::Parse($state.BootUtc).UtcDateTime.ToString('o') }
    if ($state.Target.Value -ne $needed) { throw 'Invalid local baseline' }
    Invoke-Remote "& '$remote/state.ps1' -Mode $Step -ExpectedBoot '$boot'"
    return
}

if ($Step -in 'A','B','R') {
    $traceLog = Join-Path $PSScriptRoot "$Step-trace.log"
    $lines = @(Invoke-Remote "& '$remote/record.ps1' -Phase $Step" | Tee-Object -LiteralPath $traceLog)
    $lines
    $hash = $lines | Select-String '^ETL_SHA256=([A-F0-9]{64})$' | Select-Object -First 1
    if (!$hash) { throw 'No trace returned' }
    Copy-Artifact "$Step.etl" $hash.Matches[0].Groups[1].Value
    return
}

$phase = $Step.Substring($Step.Length - 1)
$lines = @(Invoke-Remote "& '$remote/settings.ps1' -Phase $phase")
$lines
$hash = $lines | Select-String '^PNG_SHA256=([A-F0-9]{64})$' | Select-Object -First 1
if (!$hash) { throw 'No screenshot returned' }
Copy-Artifact "$phase-settings.png" $hash.Matches[0].Groups[1].Value
