param(
    [Parameter(Mandatory)][ValidateSet('192.0.2.1','192.0.2.1','192.0.2.1')][string]$Address,
    [switch]$ClearPending,
    [ValidatePattern('^[a-z0-9-]{1,32}$')][string]$RunTag
)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '../../..')).Path
$file = Join-Path $PSScriptRoot 'arm-bcd-once.ps1'
$hash = (Get-FileHash -LiteralPath $file).Hash
$runDir = if ($RunTag) { Join-Path $PSScriptRoot "kd-$RunTag" } else { $PSScriptRoot }
$kdDir = Join-Path $runDir 'kd-session'
$remote = if ($RunTag) { "C:/Games/elish-p2j-provider-20261204/arm-bcd-once-$RunTag.ps1" } else {
    'C:/Games/elish-p2j-provider-20261204/arm-bcd-once.ps1'
}
$opts = @('-o','StrictHostKeyChecking=yes','-o','BatchMode=yes','-o','ConnectTimeout=7','-o','HostKeyAlias=192.0.2.1',
    '-o',"UserKnownHostsFile=$root/secrets/known_hosts.elish",'-i',"$root/secrets/elish_ed25519")
$target = "user@$Address"
if (!$ClearPending) {
    $status = Get-Content -LiteralPath (Join-Path $kdDir 'status.json') -Raw | ConvertFrom-Json
    if ($status.State -ne 'no_debuggee' -or !(Get-Process -Id $status.WrapperPid -ErrorAction SilentlyContinue) -or
        !(Get-Process -Id $status.KdPid -ErrorAction SilentlyContinue)) { throw 'KD is not ready for a new target' }
    & scp @opts $file "${target}:$remote"
    if ($LASTEXITCODE -ne 0) { throw 'BCD script transfer failed' }
}

$mode = if ($ClearPending) { 'ClearPending' } else { 'Arm' }
$backupOption = if ($RunTag) { " -BackupTag '$RunTag'" } else { '' }
$command = "`$ErrorActionPreference='Stop'; `$ProgressPreference='SilentlyContinue'; [Console]::OutputEncoding=[Text.Encoding]::UTF8; if ((Get-FileHash -LiteralPath '$remote').Hash -ne '$hash') { throw 'BCD script SHA-256 mismatch' }; & '$remote' -Mode '$mode'$backupOption"
$encoded = [Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($command))
$result = @(& ssh @opts $target "powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -EncodedCommand $encoded")
$code = $LASTEXITCODE
$result | Tee-Object -FilePath (Join-Path $runDir "bcd-$mode.log")
if ($code -ne 0) { throw "BCD $mode failed ($code)" }
if ($ClearPending) { return }
if (!($result -match '^BCD_ONE_SHOT_ARMED=')) { throw 'Missing BCD readback marker; restart not sent' }

& (Join-Path $root 'work/tasks/gpu-nfsu-plan-20261125/reboot-bdfsid.ps1') -Address $Address |
    Tee-Object -FilePath (Join-Path $runDir 'boot-kd.log')
