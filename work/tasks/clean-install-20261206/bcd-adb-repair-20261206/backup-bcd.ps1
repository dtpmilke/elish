$ErrorActionPreference = 'Stop'
$adb = 'C:\Users\localuser\AppData\Local\Microsoft\WinGet\Packages\Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe\platform-tools\adb.exe'
$mount = '/data/local/tmp/elish-bcd-backup-ro'
$target = "$mount/EFI/Microsoft/Boot"
$backup = Join-Path $PSScriptRoot 'before-verified'
$setup = 'set -e; d=/dev/block/by-name/esp; m=/data/local/tmp/elish-bcd-backup-ro; test "$(readlink -f "$d")" = /dev/block/sda35; test "$(blockdev --getsize64 "$d")" = 1073741824; test ! -e "$m"; mkdir "$m"; if ! mount -t vfat -o ro "$d" "$m"; then rmdir "$m"; exit 1; fi; grep " $m vfat ro," /proc/mounts'
& $adb -s ELISH_SERIAL shell "su -c '$setup'"
if ($LASTEXITCODE -ne 0) { throw 'EFI read-only mount failed' }
try {
    New-Item -ItemType Directory -Path $backup | Out-Null
    $inventory = 'set -e; for f in /data/local/tmp/elish-bcd-backup-ro/EFI/Microsoft/Boot/BCD*; do test ! -f "$f" || sha256sum "$f"; done'
    $listed = & $adb -s ELISH_SERIAL shell "su -c '$inventory'"
    if ($LASTEXITCODE -ne 0) { throw 'EFI inventory failed' }
    $manifest = foreach ($entry in $listed) {
        if ($entry -notmatch '^([0-9a-f]{64})\s+\S*/(BCD(?:\.[a-z0-9_-]+)*)\s*$') { throw "Unexpected inventory: $entry" }
        $hash = $Matches[1]
        $name = $Matches[2]
        $start = [Diagnostics.ProcessStartInfo]::new($adb)
        $start.UseShellExecute = $false
        $start.RedirectStandardOutput = $true
        foreach ($arg in @('-s','ELISH_SERIAL','exec-out','su','-c',"cat $target/$name")) { $start.ArgumentList.Add($arg) }
        $path = Join-Path $backup $name
        $file = [IO.File]::Open($path,'CreateNew','Write','None')
        try {
            $process = [Diagnostics.Process]::Start($start)
            $process.StandardOutput.BaseStream.CopyTo($file)
            $process.WaitForExit()
            if ($process.ExitCode -ne 0) { throw "Cannot read $name" }
        } finally { $file.Dispose() }
        if ((Get-FileHash -LiteralPath $path).Hash -ne $hash) { throw "$name SHA256 mismatch" }
        "$hash  $name"
    }
    if (-not (Test-Path -LiteralPath (Join-Path $backup 'BCD'))) { throw 'BCD missing' }
    $manifest | Set-Content -LiteralPath (Join-Path $backup 'SHA256SUMS') -Encoding ASCII
    $manifest
    'BCD_BACKUP_VERIFIED'
} finally {
    & $adb -s ELISH_SERIAL shell "su -c 'umount $mount && rmdir $mount'"
    if ($LASTEXITCODE -ne 0) { throw 'EFI unmount failed' }
}
