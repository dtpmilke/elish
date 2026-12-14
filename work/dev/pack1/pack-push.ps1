# pack-push.ps1 - (на ПК) положить пакет на планшет в C:\elish\pkg по scp. НИЧЕГО не устанавливает.
# Пример: powershell -NoProfile -ExecutionPolicy Bypass -File C:\elish-pc\work\dev\pack1\pack-push.ps1 -Ip 192.0.2.1
param([Parameter(Mandatory = $true)][string]$Ip)
$ErrorActionPreference = 'Stop'
$sig = 'C:\elish-pc\work\dev\signed'
$pk = 'C:\elish-pc\work\dev\pack1'
$files = @("$sig\elishbat-chgctl6.sys", "$sig\elishtsens-tc2.sys", "$sig\elishwav-p3c.sys", "$sig\elishsleepst.sys",
           "$sig\nvtbb-disp.sys", "$sig\elishpcie-gpio20.sys",
           "$pk\elishsleepst_system.cmd", "$pk\pack-install.ps1", "$pk\pack-rollback.ps1")
foreach ($f in $files) { if (-not (Test-Path $f)) { throw "нет файла $f" } }   # сначала всё проверить, потом слать
$key = 'C:\elish-pc\secrets\elish_ed25519'
$o = @('-o', 'BatchMode=yes', '-o', 'IdentitiesOnly=yes', '-o', 'HostKeyAlias=192.0.2.1', '-o', 'UserKnownHostsFile=C:\elish-pc\secrets\known_hosts.elish', '-i', $key)
& ssh @o "user@$Ip" 'if not exist C:\elish\pkg mkdir C:\elish\pkg'
if ($LASTEXITCODE -ne 0) { throw 'ssh: не удалось создать C:\elish\pkg' }
foreach ($f in $files) {
  & scp @o $f "user@${Ip}:C:/elish/pkg/"
  if ($LASTEXITCODE -ne 0) { throw "scp не удался: $f" }
  Write-Host "ok $f"
}
Write-Host 'Готово. DRY-RUN на планшете: & ([scriptblock]::Create((Get-Content -Raw -Encoding UTF8 C:\elish\pkg\pack-install.ps1)))'
