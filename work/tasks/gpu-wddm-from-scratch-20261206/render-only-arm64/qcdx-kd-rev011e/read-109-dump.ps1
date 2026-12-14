param([string]$Prefix = 'active-adb',[switch]$Saved)
$ErrorActionPreference = 'Stop'
$adb = 'C:\Users\localuser\AppData\Local\Microsoft\WinGet\Packages\Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe\platform-tools\adb.exe'
$source = if ($Saved) { '/dev/elish-win-109-dump-ro/Windows/MEMORY.DMP' } else { '/dev/elish-win-109-dump-ro/pagefile.sys' }

function Read-AdbBinary([string]$Command,[IO.Stream]$Target) {
    $start = [Diagnostics.ProcessStartInfo]::new($adb)
    $start.UseShellExecute = $false
    $start.RedirectStandardOutput = $true
    foreach ($arg in @('-s','ELISH_SERIAL','exec-out','su','-c',$Command)) { $start.ArgumentList.Add($arg) }
    $process = [Diagnostics.Process]::Start($start)
    try {
        $process.StandardOutput.BaseStream.CopyTo($Target)
        $process.WaitForExit()
        if ($process.ExitCode -ne 0) { throw "ADB stream failed: $($process.ExitCode)" }
    } finally { $process.Dispose() }
}

$mount = 'set -e; m=/dev/elish-win-109-dump-ro; d=/dev/block/by-name/win; test "$(readlink -f "$d")" = /dev/block/sda36; test ! -e "$m"; mkdir "$m"; /system_ext/bin/mount.ntfs -o ro,norecover "$d" "$m" || { rmdir "$m"; exit 1; }; grep " $m " /proc/mounts'
& $adb -s ELISH_SERIAL shell "su -c '$mount'"
if ($LASTEXITCODE -ne 0) { throw 'Readonly mount failed' }
try {
    $header = [IO.MemoryStream]::new()
    try {
        Read-AdbBinary "head -c 8192 $source" $header
        $bytes = $header.ToArray()
    } finally { $header.Dispose() }
    if ($bytes.Length -ne 8192 -or [Text.Encoding]::ASCII.GetString($bytes,0,8) -ne 'PAGEDU64') {
        throw 'No valid dump header in pagefile'
    }
    if ([BitConverter]::ToUInt32($bytes,0x38) -ne 0x109) { throw "Expected 0x109 dump" }
    $length = [BitConverter]::ToInt64($bytes,0xFA0)
    $diskLength = & $adb -s ELISH_SERIAL shell "su -c 'stat -c %s $source'"
    if ($LASTEXITCODE -ne 0 -or $length -lt 8192 -or $length -gt [long]$diskLength) { throw 'Invalid dump length' }
    $context = '{0:x16}' -f [BitConverter]::ToUInt64($bytes,0x50)
    $out = Join-Path $PSScriptRoot "$Prefix-$context.dmp"
    'BUGCHECK=0x{0:X} CONTEXT={1} TYPE={2} BYTES={3} PATH={4}' -f [BitConverter]::ToUInt32($bytes,0x38),
        $context,[BitConverter]::ToUInt32($bytes,0xF98),$length,$out
    $file = [IO.File]::Open($out,'CreateNew','Write','None')
    try {
        Read-AdbBinary "head -c $length $source" $file
        if ($file.Length -ne $length) { throw 'Incomplete dump transfer' }
    } finally { $file.Dispose() }
    $hash = (Get-FileHash -LiteralPath $out).Hash
    $remoteHash = & $adb -s ELISH_SERIAL shell "su -c 'head -c $length $source | sha256sum'"
    if ($LASTEXITCODE -ne 0 -or $remoteHash -notmatch "^$hash\s") { throw 'SHA256 mismatch' }
    "VERIFIED=$hash"
} finally {
    & $adb -s ELISH_SERIAL shell "su -c 'umount /dev/elish-win-109-dump-ro && rmdir /dev/elish-win-109-dump-ro'"
    if ($LASTEXITCODE -ne 0) { throw 'Readonly unmount failed' }
}
