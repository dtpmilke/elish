$ErrorActionPreference = 'Stop'
$adb = 'C:\Users\localuser\AppData\Local\Microsoft\WinGet\Packages\Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe\platform-tools\adb.exe'
$root = '/data/local/tmp/elish-setup-logs-ro'
$destination = Join-Path $PSScriptRoot ('setup-adb-{0:yyyyMMdd-HHmmss}' -f (Get-Date))
$mount = 'set -e; m=/data/local/tmp/elish-setup-logs-ro; d=/dev/block/by-name/win; test "$(readlink -f "$d")" = /dev/block/sda36; test ! -e "$m"; mkdir "$m"; /system_ext/bin/mount.ntfs -o ro,norecover "$d" "$m" || { rmdir "$m"; exit 1; }; grep " $m fuseblk ro," /proc/mounts'
& $adb -s ELISH_SERIAL shell "su -c '$mount'"
if ($LASTEXITCODE -ne 0) { throw 'Read-only mount failed' }
try {
    New-Item -ItemType Directory -Path $destination | Out-Null
    $paths = @(
        'Windows/Panther/setuperr.log', 'Windows/Panther/setupact.log',
        'Windows/Panther/UnattendGC/setuperr.log', 'Windows/Panther/UnattendGC/setupact.log',
        'Windows/Panther/UnattendGC/diagerr.xml', 'Windows/Setup/State/State.ini',
        'Windows/System32/winevt/Logs/Setup.evtx', 'Windows/System32/winevt/Logs/System.evtx',
        'Windows/System32/winevt/Logs/Microsoft-Windows-WLAN-AutoConfig%4Operational.evtx',
        'Windows/System32/winevt/Logs/Microsoft-Windows-Kernel-PnP%4Configuration.evtx',
        'Windows/nvtbb.log', 'Windows/elish-wifi.log', 'Windows/elish-wifi-startup.log',
        'Windows/Panther/setup.etl', 'Windows/INF/setupapi.dev.log',
        'Windows/INF/setupapi.offline.log', 'Windows/Logs/MoSetup/BlueBox.log'
    )
    foreach ($relative in $paths) {
        $source = "$root/$relative"
        $lengthText = & $adb -s ELISH_SERIAL shell "su -c 'test -f $source && stat -c %s $source'"
        if ($LASTEXITCODE -ne 0) { "MISSING $relative"; continue }
        $length = [long]$lengthText
        if ($length -gt 32MB) { "SKIP $relative $length bytes"; continue }
        $start = [Diagnostics.ProcessStartInfo]::new($adb)
        $start.UseShellExecute = $false
        $start.RedirectStandardOutput = $true
        foreach ($arg in @('-s','ELISH_SERIAL','exec-out','su','-c',"cat $source")) { $start.ArgumentList.Add($arg) }
        $file = [IO.File]::Open((Join-Path $destination ($relative -replace '/','-')),'CreateNew','Write','None')
        try {
            $process = [Diagnostics.Process]::Start($start)
            $process.StandardOutput.BaseStream.CopyTo($file)
            $process.WaitForExit()
            if ($process.ExitCode -ne 0 -or $file.Length -ne $length) { throw "Incomplete copy of $relative" }
        } finally { $file.Dispose() }
        "COPIED $relative $length bytes"
    }
    "SETUP_LOG_DIRECTORY=$destination"
} finally {
    & $adb -s ELISH_SERIAL shell "su -c 'umount $root && rmdir $root'"
    if ($LASTEXITCODE -ne 0) { throw 'Unmount failed' }
}
