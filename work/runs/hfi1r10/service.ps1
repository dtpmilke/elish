param([ValidateSet('state','stage','arm','end','rollback')][string]$Action)
$ErrorActionPreference='Stop'
$ssh='C:/Program Files/Git/usr/bin/ssh.exe'
$scp='C:/Program Files/Git/usr/bin/scp.exe'
$options=@('-o','HostKeyAlias=192.0.2.1','-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=8','-o','BatchMode=yes','-i','C:/elish-pc/secrets/elish_ed25519')
$peer='user@192.0.2.1'
$dir='C:/elish/pkg/hfi1r10'
if ($Action -eq 'state') {
  & $ssh @options $peer 'hostname'
  exit $LASTEXITCODE
}
if ($Action -eq 'stage') {
  & $scp @options -r (Join-Path $PSScriptRoot 'package/hfi1r10') "${peer}:/elish/pkg/"
  if ($LASTEXITCODE -ne 0) {exit $LASTEXITCODE}
}
$script=@{stage='apply';arm='arm-control';end='end';rollback='rollback'}[$Action]
& $ssh @options $peer "powershell -NoProfile -ExecutionPolicy Bypass -File $dir/$script.ps1"
exit $LASTEXITCODE
