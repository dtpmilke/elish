param(
    [Parameter(Mandatory)][ValidateSet('Enable','Restore')][string]$Action,
    [Parameter(Mandatory)][ValidateSet('192.0.2.1','192.0.2.1','192.0.2.1')][string]$Address,
    [Parameter(Mandatory)][ValidateRange(1,2147483647)][long]$ExpectedBootRecord
)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '../../..')).Path
$file = Join-Path $PSScriptRoot 'qdi-diagnostic-setting.ps1'
$hash = (Get-FileHash -LiteralPath $file).Hash
$remoteDir = 'C:/Games/elish-qdi-observe-20261205'
$remote = "$remoteDir/qdi-diagnostic-setting.ps1"
$target = "user@$Address"
$options = @('-o','StrictHostKeyChecking=yes','-o','BatchMode=yes','-o','ConnectTimeout=7','-o','HostKeyAlias=192.0.2.1',
    '-o',"UserKnownHostsFile=$root/secrets/known_hosts.elish",'-i',"$root/secrets/elish_ed25519")

function Invoke-Remote([string]$Body) {
    $prefix = '$ErrorActionPreference="Stop"; $ProgressPreference="SilentlyContinue"; if ($env:COMPUTERNAME -ne "REDACTED") { throw "Unexpected host" }; '
    $encoded = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($prefix + $Body))
    & ssh @options $target "powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -EncodedCommand $encoded"
    if ($LASTEXITCODE -ne 0) { throw "QDI diagnostic setting step failed ($LASTEXITCODE)" }
}

if ($Action -eq 'Enable') {
    $flush = & (Join-Path $PSScriptRoot 'run-flush-tlb-step.ps1') -Action Read -Address $Address |
        Where-Object {$_ -like 'FLUSH_STATE=*'} | Select-Object -First 1
    if (!$flush) { throw 'Could not verify running p2j and qcsmmu' }
    $state = $flush.Substring(12) | ConvertFrom-Json
    if ($state.BootRecord -ne $ExpectedBootRecord -or $state.Value -ne 1 -or $state.EnableSystemCache -ne 1) {
        throw 'Unexpected live baseline'
    }
    Invoke-Remote "New-Item -ItemType Directory -Path '$remoteDir' | Out-Null"
    & scp @options $file "${target}:$remote"
    if ($LASTEXITCODE -ne 0) { throw 'QDI diagnostic script transfer failed' }
}
Invoke-Remote "if ((Get-FileHash -LiteralPath '$remote').Hash -ne '$hash') { throw 'QDI diagnostic script hash mismatch' }; & '$remote' -Action '$Action' -ExpectedBootRecord $ExpectedBootRecord"
