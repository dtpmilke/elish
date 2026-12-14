$ErrorActionPreference='Stop'
if ($env:COMPUTERNAME -ne 'REDACTED') { throw 'Unexpected host' }
$stage='C:\Games\NFSU-install-20261125'
$game='C:\Program Files (x86)\EA GAMES\Need for Speed Underground'
foreach ($dir in $stage,$game) {
    if ((Get-Item -LiteralPath $dir).Attributes -band [IO.FileAttributes]::ReparsePoint) { throw "Unexpected directory: $dir" }
}
$source=Join-Path $stage 'Speed.before-disc-restore-20261125.bin'
$target=Join-Path $game 'Speed.exe'
$temporary=Join-Path $stage 'Speed.user-restore-20261125.tmp'
$discBackup=Join-Path $stage 'Speed.disc-exe-before-user-restore-20261125.bin'
$userSha='C0FAD450912952F53809A54690D235AA8B4E25B9F46650693C7CBEE1B4C074B7'
$discSha='8312B032015D4CA83908CAB615971140530D0BA436DBCB33095C1986B3C066B6'
if (Get-Process -Name speed -ErrorAction SilentlyContinue) { throw 'NFS is running' }
foreach ($file in $source,$target) {
    $item=Get-Item -LiteralPath $file -Force
    if ($item.PSIsContainer -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) { throw "Unexpected file: $file" }
}
if ((Get-FileHash -LiteralPath $source).Hash -ne $userSha) { throw 'Unexpected backup hash' }
$before=(Get-FileHash -LiteralPath $target).Hash
if ($before -eq $userSha) { 'USER_EXE_ALREADY_PRESENT'; return }
if ($before -ne $discSha -or (Test-Path -LiteralPath $discBackup) -or (Test-Path -LiteralPath $temporary)) {
    throw 'Unexpected destination; nothing overwritten'
}
[IO.File]::Copy($source,$temporary,$false)
if ((Get-FileHash -LiteralPath $temporary).Hash -ne $userSha) { throw 'Staged restore mismatch' }
(Get-Item -LiteralPath $temporary -Force).IsReadOnly=$false
[IO.File]::Replace($temporary,$target,$discBackup)
if ((Get-FileHash -LiteralPath $target).Hash -ne $userSha -or (Get-FileHash -LiteralPath $discBackup).Hash -ne $discSha) {
    throw 'Restore readback mismatch'
}
"USER_EXE_RESTORED SHA256=$userSha"
