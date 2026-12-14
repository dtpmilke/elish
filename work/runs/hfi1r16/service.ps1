param([Parameter(Mandatory)][ValidateSet('state','stage','arm','disarm','end','rollback')][string]$Action)
$ErrorActionPreference='Stop'
$ssh='C:/Program Files/Git/usr/bin/ssh.exe'
$scp='C:/Program Files/Git/usr/bin/scp.exe'
$options=@('-o','HostKeyAlias=192.0.2.1','-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=8',
           '-o','BatchMode=yes','-i','C:/elish-pc/secrets/elish_ed25519')
$peer='user@192.0.2.1'
$dir='C:/elish/pkg/hfi1r16'
if ($Action -eq 'state') {
    & $ssh @options $peer 'hostname'
    exit $LASTEXITCODE
}
$package=Join-Path $PSScriptRoot 'package/hfi1r16'
$manifest=Get-Content -LiteralPath (Join-Path $PSScriptRoot 'package/manifest.json') -Raw | ConvertFrom-Json
$entry=@{stage='apply';arm='arm-control';disarm='autostart-prep';end='end';rollback='rollback'}[$Action]
$files=@("$entry.ps1")
if ($Action -eq 'stage') {
    $files=@('switch.ps1','apply.ps1','autostart-prep.ps1','arm-control.ps1','end.ps1','rollback.ps1',
             'qcdxkm8250.signed.sys','qcdxkm8250.r9.sys')
} elseif ($Action -eq 'rollback') {
    $files+=@('autostart-prep.ps1','switch.ps1','qcdxkm8250.r9.sys')
} elseif ($Action -in @('arm','end')) {
    $files+='autostart-prep.ps1'
}
$checks=@('$ErrorActionPreference="Stop"')
foreach ($file in $files) {
    $sha=$manifest.files.$file
    if ($sha -notmatch '^[a-f0-9]{64}$' -or (Get-FileHash -LiteralPath (Join-Path $package $file)).Hash -ne $sha) {
        throw "Local package mismatch: $file"
    }
    $checks+="if ((Get-FileHash -LiteralPath '$dir/$file' -Algorithm SHA256).Hash -ne '$sha') { throw 'Remote package mismatch: $file' }"
}
if ($Action -eq 'stage') {
    & $scp @options -r $package "${peer}:/elish/pkg/"
    if ($LASTEXITCODE) { exit $LASTEXITCODE }
}
$extra=if ($Action -eq 'disarm') {' -Cancel'} else {''}
$checks+="& '$dir/$entry.ps1'$extra"
$encoded=[Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes(($checks -join [Environment]::NewLine)))
& $ssh @options $peer "powershell -NoProfile -ExecutionPolicy Bypass -EncodedCommand $encoded"
exit $LASTEXITCODE
