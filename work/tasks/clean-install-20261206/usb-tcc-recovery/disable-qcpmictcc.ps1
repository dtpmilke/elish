$ErrorActionPreference = 'Stop'
$log = Join-Path $PSScriptRoot 'offline-usb-fix.log'
$backup = Join-Path $PSScriptRoot ('SYSTEM-before-qcpmictcc-{0:yyyyMMdd-HHmmss}.hiv' -f (Get-Date))
$mount = "ElishUsbTcc_$PID"
$registry = [Microsoft.Win32.Registry]::LocalMachine
$edits = New-Object 'System.Collections.Generic.List[object]'
Start-Transcript -LiteralPath $log -Force | Out-Null
try {
    $disk = @(Get-Disk | Where-Object {
        $_.FriendlyName -eq 'Qualcomm MMC Storage' -and $_.BusType -eq 'USB' -and $_.Size -eq 125501964288
    })
    if ($disk.Count -ne 1 -or $disk[0].IsOffline -or $disk[0].IsReadOnly) { throw 'Expected one writable tablet disk' }
    $part = Get-Partition -DiskNumber $disk[0].Number -PartitionNumber 36
    if ($part.Size -ne 70472675328 -or $part.Guid -ne '{623aefc2-9ee1-42d3-a1d3-14dbbdfff38c}') {
        throw 'Unexpected Windows partition identity'
    }
    if ($part.DriveLetter -notmatch '^[A-Z]$') {
        $part | Add-PartitionAccessPath -AssignDriveLetter
        $part = Get-Partition -DiskNumber $disk[0].Number -PartitionNumber 36
    }
    if ($part.DriveLetter -notmatch '^[A-Z]$') { throw 'Windows volume has no drive letter' }
    $volume = Get-Volume -DriveLetter $part.DriveLetter
    if ($volume.FileSystem -ne 'NTFS' -or $volume.FileSystemLabel -ne 'Windows') { throw 'Unexpected volume' }
    $hive = "$($part.DriveLetter):\Windows\System32\config\SYSTEM"
    & reg.exe load "HKLM\$mount" $hive
    if ($LASTEXITCODE -ne 0) { throw 'SYSTEM hive load failed' }
    try {
        & reg.exe save "HKLM\$mount" $backup
        if ($LASTEXITCODE -ne 0) { throw 'SYSTEM backup failed' }
        "SYSTEM_BACKUP=$backup"
        $select = $registry.OpenSubKey("$mount\Select")
        try { $ids = @($select.GetValue('Default'),$select.GetValue('Current')) | Where-Object { $_ -gt 0 } | Sort-Object -Unique }
        finally { $select.Dispose() }
        if (-not $ids) { throw 'No Windows control set found' }
        foreach ($id in $ids) {
            $path = "$mount\ControlSet{0:D3}\Services\qcpmictcc" -f $id
            $key = $registry.OpenSubKey($path,$true)
            if (-not $key) { throw 'qcpmictcc service is missing' }
            try {
                $image = $key.GetValue('ImagePath',$null,'DoNotExpandEnvironmentNames')
                $start = $key.GetValue('Start')
                if ($image -notmatch '(?i)\\qcpmictcc8250\.sys$' -or $start -ne 3) {
                    throw "Unexpected qcpmictcc binding or Start=$start"
                }
                $override = $key.OpenSubKey('StartOverride')
                if ($override) {
                    try { if ($override.ValueCount -ne 0) { throw 'qcpmictcc has a StartOverride; inspect before modifying' } }
                    finally { $override.Dispose() }
                }
                $edits.Add(@{Path=$path;Start=$start})
                $key.SetValue('Start',4,'DWord')
                $key.Flush()
                if ($key.GetValue('Start') -ne 4) { throw 'qcpmictcc Start verification failed' }
                "CONTROLSET=$id SERVICE=qcpmictcc START_BEFORE=$start START_AFTER=4 IMAGE=$image"
            } finally { $key.Dispose() }
        }
    } catch {
        foreach ($edit in $edits) {
            $key = $registry.OpenSubKey($edit.Path,$true)
            try { $key.SetValue('Start',$edit.Start,'DWord'); $key.Flush() } finally { $key.Dispose() }
        }
        throw
    } finally {
        & reg.exe unload "HKLM\$mount"
        if ($LASTEXITCODE -ne 0) { throw 'SYSTEM hive unload failed' }
    }
    "WINDOWS_REGISTRY_SAVED BACKUP_SHA256=$((Get-FileHash -LiteralPath $backup).Hash)"
    & mountvol.exe "$($part.DriveLetter):" /D
    if ($LASTEXITCODE -ne 0) { throw 'Saved fix, but Windows drive letter removal failed' }
    'USB_TCC_DISABLED_DISMOUNTED'
} catch {
    "USB_TCC_FIX_FAILED $($_.Exception.Message)"
    throw
} finally { Stop-Transcript | Out-Null }
