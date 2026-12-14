$ErrorActionPreference='Stop'
if ($env:COMPUTERNAME -ne 'REDACTED') { throw 'Unexpected host' }
$game='C:\Program Files (x86)\EA GAMES\Need for Speed Underground'
$stage='C:\Games\NFSU-install-20261125'
foreach ($dir in $game,$stage) {
    $item=Get-Item -LiteralPath $dir -Force
    if (-not $item.PSIsContainer -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) { throw "Unexpected directory: $dir" }
}
if (Get-Process -Name speed -ErrorAction SilentlyContinue) { throw 'NFS is running' }
$src='F:\SPEED.EXE'
$dst=Join-Path $game 'Speed.exe'
$backup=Join-Path $stage 'Speed.before-disc-restore-20261125.bin'
$tmp=Join-Path $stage 'Speed.verified-disc-restore-20261125.tmp'
$original='8312B032015D4CA83908CAB615971140530D0BA436DBCB33095C1986B3C066B6'
$modified='C0FAD450912952F53809A54690D235AA8B4E25B9F46650693C7CBEE1B4C074B7'
if (Test-Path -LiteralPath $backup) { throw 'Backup already exists; nothing overwritten' }
if ((Get-Item -LiteralPath $dst -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Unexpected game EXE link' }
if ((Get-FileHash -LiteralPath $src).Hash -ne $original -or (Get-FileHash -LiteralPath $dst).Hash -ne $modified) {
    throw 'Source or installed EXE changed; nothing overwritten'
}
if (-not (Test-Path -LiteralPath $tmp)) { [IO.File]::Copy($src,$tmp,$false) }
$temporary=Get-Item -LiteralPath $tmp -Force
if ($temporary.PSIsContainer -or ($temporary.Attributes -band [IO.FileAttributes]::ReparsePoint)) { throw 'Unexpected staged file' }
if ((Get-FileHash -LiteralPath $tmp).Hash -ne $original) { throw 'Verified disc copy mismatch' }
if ($temporary.IsReadOnly) { $temporary.IsReadOnly=$false }
[IO.File]::Replace($tmp,$dst,$backup)
if ((Get-FileHash -LiteralPath $dst).Hash -ne $original -or (Get-FileHash -LiteralPath $backup).Hash -ne $modified) {
    throw 'Replace verification failed; preserve both files'
}
"ORIGINAL_RESTORED=$dst"
"BACKUP=$backup"
'EXE_ONLY_RESTORED_NOT_LAUNCHED'
