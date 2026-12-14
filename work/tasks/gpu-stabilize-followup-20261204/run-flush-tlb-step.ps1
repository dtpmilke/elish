param(
    [Parameter(Mandatory)][ValidateSet('Stage','Read','Apply','Restore','SettingsA','SettingsB')][string]$Action,
    [Parameter(Mandatory)][ValidateSet('192.0.2.1','192.0.2.1','192.0.2.1')][string]$Address,
    [long]$ExpectedBoot = 0
)
$ErrorActionPreference = 'Stop'
if ($Action -in 'Apply','Restore' -and $ExpectedBoot -le 0) { throw 'The authenticated boot record is required' }
$root = (Resolve-Path (Join-Path $PSScriptRoot '../../..')).Path
$remote = 'C:/Games/elish-flush-tlb-20261204'
$file = Join-Path $PSScriptRoot 'flush-tlb-transaction.ps1'
$target = "user@$Address"
$options = @('-o','StrictHostKeyChecking=yes','-o','BatchMode=yes','-o','ConnectTimeout=7','-o','HostKeyAlias=192.0.2.1',
    '-o',"UserKnownHostsFile=$root/secrets/known_hosts.elish",'-i',"$root/secrets/elish_ed25519")

function Run-Remote([string]$Body) {
    $prefix = '$ErrorActionPreference="Stop"; $ProgressPreference="SilentlyContinue"; if ($env:COMPUTERNAME -ne "REDACTED") { throw "Unexpected host" }; '
    $encoded = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($prefix + $Body))
    $lines = @(& ssh @options $target "powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -EncodedCommand $encoded")
    $code = $LASTEXITCODE
    $lines
    if ($code -ne 0) { throw "FlushTLB step failed ($code)" }
}

if ($Action -eq 'Stage') {
    Run-Remote "New-Item -ItemType Directory -Path '$remote' | Out-Null"
    & scp @options $file "${target}:$remote/"
    if ($LASTEXITCODE -ne 0) { throw 'Could not prepare the transaction script' }
}
if ($Action -in 'SettingsA','SettingsB') {
    $phase = $Action.Substring($Action.Length - 1)
    $screen = Join-Path $root 'work/tasks/gpu-swarm-20261204/system-cache-live-20261204/settings.ps1'
    $screenHash = (Get-FileHash -LiteralPath $screen).Hash
    if ($phase -eq 'A') {
        & scp @options $screen "${target}:$remote/settings.ps1"
        if ($LASTEXITCODE -ne 0) { throw 'Could not transfer the Settings capture script' }
    }
    $lines = @(Run-Remote "if ((Get-FileHash -LiteralPath '$remote/settings.ps1').Hash -ne '$screenHash') { throw 'Capture script hash mismatch' }; & '$remote/settings.ps1' -Phase '$phase'")
    $marker = $lines | Select-String '^PNG_SHA256=([0-9A-F]{64})$' | Select-Object -First 1
    if (!$marker) { throw 'No comparable image was captured' }
    $image = Join-Path $PSScriptRoot "flush-tlb-$phase-settings.png"
    if ((Test-Path -LiteralPath $image) -or (Test-Path -LiteralPath "$image.partial")) { throw 'Settings artifact already exists' }
    & scp @options "${target}:$remote/$phase-settings.png" "$image.partial"
    if ($LASTEXITCODE -ne 0 -or (Get-FileHash -LiteralPath "$image.partial").Hash -ne $marker.Matches[0].Groups[1].Value) {
        throw 'Settings image copy or hash failed'
    }
    [IO.File]::Move("$image.partial",$image)
    'FLUSH_SETTINGS_CAPTURE_OK=' + $image
    return
}
$hash = (Get-FileHash -LiteralPath $file).Hash
$mode = if ($Action -eq 'Stage') { 'Read' } else { $Action }
$payload = "$remote/flush-tlb-transaction.ps1"
Run-Remote "if ((Get-FileHash -LiteralPath '$payload').Hash -ne '$hash') { throw 'Transaction script hash mismatch' }; & '$payload' -Action '$mode' -ExpectedBoot $ExpectedBoot"
