param([switch]$Active)
$ErrorActionPreference = 'Stop'
$log = Join-Path $PSScriptRoot 'enable-crash-dump.log'
$backup = Join-Path $PSScriptRoot ('SYSTEM-before-crash-dump-{0:yyyyMMdd-HHmmss}.hiv' -f (Get-Date))
$mount = "ElishCrashDump_$PID"
$registry = [Microsoft.Win32.Registry]::LocalMachine
Start-Transcript -LiteralPath $log -Force | Out-Null
try {
    $disk = @(Get-Disk | Where-Object {
        $_.FriendlyName -eq 'Qualcomm MMC Storage' -and $_.BusType -eq 'USB' -and $_.Size -eq 125501964288
    })
    if ($disk.Count -ne 1) { throw 'Expected exactly one Qualcomm tablet' }
    $part = Get-Partition -DiskNumber $disk[0].Number -PartitionNumber 36
    if ($part.Size -ne 70472675328) { throw 'Unexpected Windows partition size' }
    if ($part.DriveLetter -notmatch '^[A-Z]$') {
        $part | Add-PartitionAccessPath -AssignDriveLetter
        $part = Get-Partition -DiskNumber $disk[0].Number -PartitionNumber 36
    }
    if ($part.DriveLetter -notmatch '^[A-Z]$') { throw 'Windows partition has no drive letter' }
    $volume = Get-Volume -DriveLetter $part.DriveLetter
    if ($volume.FileSystem -ne 'NTFS' -or $volume.FileSystemLabel -ne 'Windows') { throw 'Unexpected filesystem or label' }
    $hive = "$($part.DriveLetter):\Windows\System32\config\SYSTEM"
    & reg.exe load "HKLM\$mount" $hive
    if ($LASTEXITCODE -ne 0) { throw 'SYSTEM load failed' }
    try {
        & reg.exe save "HKLM\$mount" $backup
        if ($LASTEXITCODE -ne 0) { throw 'SYSTEM backup failed' }
        $select = $registry.OpenSubKey("$mount\Select")
        try { $sets = @($select.GetValue('Default'), $select.GetValue('Current')) | Where-Object { $_ -gt 0 } | Sort-Object -Unique }
        finally { $select.Dispose() }
        if (-not $sets) { throw 'No Windows control set found' }
        foreach ($id in $sets) {
            $control = "$mount\ControlSet{0:D3}\Control" -f $id
            $memory = $registry.OpenSubKey("$control\Session Manager\Memory Management", $true)
            try {
                $paging = @($memory.GetValue('PagingFiles') | Where-Object { $_ -and $_.Trim() })
                if (-not $paging) {
                    $memory.SetValue('PagingFiles', [string[]]@('?:\pagefile.sys'), 'MultiString')
                }
                "ControlSet=$id PagingFiles=$($memory.GetValue('PagingFiles') -join ', ')"
            } finally { $memory.Dispose() }
            $crash = $registry.OpenSubKey("$control\CrashControl", $true)
            try {
                $mode = if ($Active) { 1 } else { 2 }
                $settings = @{ CrashDumpEnabled=$mode; AutoReboot=0; LogEvent=1; AlwaysKeepMemoryDump=1 }
                if ($Active) { $settings.FilterPages = 1 }
                foreach ($entry in $settings.GetEnumerator()) { $crash.SetValue($entry.Key, $entry.Value, 'DWord') }
                $target = '%SystemRoot%\MEMORY.DMP'
                $crash.SetValue('DumpFile', $target, 'ExpandString')
                $crash.Flush()
                foreach ($entry in $settings.GetEnumerator()) {
                    if ($crash.GetValue($entry.Key) -ne $entry.Value) { throw "Verification failed for $($entry.Key)" }
                }
                if ($crash.GetValue('DumpFile', $null, 'DoNotExpandEnvironmentNames') -ne $target) {
                    throw 'Dump path verification failed'
                }
                "ControlSet=$id CrashDumpEnabled=$mode FilterPages=$($crash.GetValue('FilterPages')) AutoReboot=0 DumpFile=$target"
            } finally { $crash.Dispose() }
        }
    } finally {
        & reg.exe unload "HKLM\$mount"
        if ($LASTEXITCODE -ne 0) { throw 'SYSTEM unload failed' }
    }
    "DUMP_SETTINGS_SAVED Backup=$backup"
} finally { Stop-Transcript | Out-Null }
