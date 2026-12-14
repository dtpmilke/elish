param(
    [Parameter(Mandatory)][ValidateSet('192.0.2.1','192.0.2.1','192.0.2.1')][string]$Address,
    [Parameter(Mandatory)][ValidateRange(1,2147483647)][int]$GamePid,
    [Parameter(Mandatory)][ValidateSet('Enter','Escape','Up','Down','Left','Right')][string]$Key,
    [ValidateRange(80,5000)][int]$HoldMilliseconds=120
)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '../../..')).Path
$target = "user@$Address"
$options = @('-o','StrictHostKeyChecking=yes','-o','BatchMode=yes','-o','ConnectTimeout=7','-o','HostKeyAlias=192.0.2.1',
    '-o',"UserKnownHostsFile=$root/secrets/known_hosts.elish",'-i',"$root/secrets/elish_ed25519")
$token = [guid]::NewGuid().ToString('N')
$file = Join-Path $PSScriptRoot "nfsu-input-$token.remote.ps1"
$remote = "C:/Games/elish-nfsu-wrapper-20261204/nfsu-input-$token.ps1"
$source = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'nfsu-game-input.ps1') -Raw
$source.Replace('__ELISH_GAME_PID__',[string]$GamePid).Replace('__ELISH_GAME_KEY__',$Key).Replace('__ELISH_GAME_HOLD__',[string]$HoldMilliseconds) |
    Set-Content -LiteralPath $file -Encoding utf8
try {
    $hash = (Get-FileHash -LiteralPath $file).Hash
    & scp @options $file "${target}:$remote"
    if ($LASTEXITCODE -ne 0) { throw 'Input transfer failed' }
    $body = '$ErrorActionPreference="Stop"; $ProgressPreference="SilentlyContinue"; if ($env:COMPUTERNAME -ne "REDACTED") { throw "Unexpected host" }; '
    $body += "if ((Get-FileHash -LiteralPath '$remote').Hash -ne '$hash') { throw 'Stage hash mismatch' }; try { & '$remote' } finally { Remove-Item -LiteralPath '$remote' }"
    $encoded = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($body))
    & ssh @options $target "powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -EncodedCommand $encoded"
    if ($LASTEXITCODE -ne 0) { throw "Game input failed ($LASTEXITCODE)" }
} finally {
    Remove-Item -LiteralPath $file
}
