param([ValidatePattern('^[a-zA-Z0-9-]+$')][string]$RunId)
$ErrorActionPreference = 'Stop'
$iso = 'C:\elish-pc\work\Windows11_Client_arm64_ru-ru_26300_9457.iso'
$driverRoot = Join-Path (Split-Path -Parent $PSScriptRoot) 'driver-backup'
$runDirectory = if ($RunId) { Join-Path $PSScriptRoot $RunId } else { $PSScriptRoot }
New-Item -ItemType Directory -Path $runDirectory -Force | Out-Null
$log = Join-Path $runDirectory 'redeploy.log'
$state = Join-Path $runDirectory 'format-started.txt'
$registry = [Microsoft.Win32.Registry]::LocalMachine
Start-Transcript -LiteralPath $log -Append | Out-Null
try {
    if (Test-Path -LiteralPath $state) { throw 'A redeploy already started; inspect the log before retrying' }
    $disk = @(Get-Disk | Where-Object {
        $_.FriendlyName -eq 'Qualcomm MMC Storage' -and $_.BusType -eq 'USB' -and $_.Size -eq 125501964288
    })
    if ($disk.Count -ne 1 -or $disk[0].PartitionStyle -ne 'GPT' -or $disk[0].IsReadOnly -or $disk[0].IsOffline) {
        throw 'Expected one writable tablet disk'
    }
    $number = $disk[0].Number
    $windows = Get-Partition -DiskNumber $number -PartitionNumber 36
    $efi = Get-Partition -DiskNumber $number -PartitionNumber 35
    if ($windows.Size -ne 70472675328 -or $efi.Size -ne 1073741824 -or
        $windows.GptType -ne '{EBD0A0A2-B9E5-4433-87C0-68B6B72699C7}' -or
        $efi.GptType -ne '{C12A7328-F81F-11D2-BA4B-00A0C93EC93B}') {
        throw 'Unexpected tablet GPT layout'
    }
    $partitionId = $windows.Guid
    $partitionOffset = $windows.Offset
    if (-not $partitionId) { throw 'Missing Windows partition ID' }
    if ($windows.DriveLetter -notmatch '^[A-Z]$') {
        $windows | Add-PartitionAccessPath -AssignDriveLetter
        $windows = Get-Partition -DiskNumber $number -PartitionNumber 36
    }
    if ($windows.DriveLetter -notmatch '^[A-Z]$') { throw 'No drive letter for Windows partition' }
    $letter = $windows.DriveLetter
    $root = "${letter}:\"
    $targetVolume = Get-Volume -DriveLetter $letter
    if ($targetVolume.FileSystem -ne 'NTFS' -or $targetVolume.FileSystemLabel -ne 'Windows' -or
        -not (Test-Path -LiteralPath (Join-Path $root 'Windows\System32\ntoskrnl.exe'))) {
        throw 'Target is not the previously installed Windows volume'
    }
    $image = Get-DiskImage -ImagePath $iso
    if (-not $image.Attached) { $image = Mount-DiskImage -ImagePath $iso -PassThru }
    $isoVolume = $image | Get-Volume
    if ($isoVolume.FileSystem -ne 'UDF' -or $isoVolume.DriveLetter -notmatch '^[A-Z]$') { throw 'Unexpected ISO volume' }
    $wim = "$($isoVolume.DriveLetter):\sources\install.wim"
    $metadata = & dism.exe /English /Get-WimInfo "/WimFile:$wim" /Index:3
    $metadata
    if ($LASTEXITCODE -ne 0 -or -not ($metadata -match '^Architecture\s*:\s*arm64\s*$') -or
        -not ($metadata -match '^Name\s*:\s*Windows 11 Pro\s*$') -or
        -not ($metadata -match '^ServicePack Build\s*:\s*9457\s*$')) { throw 'Unexpected Windows image' }
    $drivers = @(Get-ChildItem -LiteralPath $driverRoot -Directory)
    if ($drivers.Count -ne 45 -or -not (Test-Path -LiteralPath (
        Join-Path $driverRoot 'qcpep.wd8250.inf_arm64_5946bbfc6d49db89\qcpep.wd8250.inf'))) {
        throw 'Expected the known tablet driver backup'
    }
    $target = Get-Partition -DriveLetter $letter
    if ($target.DiskNumber -ne $number -or $target.PartitionNumber -ne 36 -or $target.Guid -ne $partitionId) {
        throw 'Drive letter changed before format'
    }
    "WINDOWS_ONLY disk=$number partition=36 guid=$partitionId root=$root source=$wim"
    "disk=$number partition=36 guid=$partitionId $(Get-Date -Format o)" | Set-Content -LiteralPath $state
    Format-Volume -DriveLetter $letter -FileSystem NTFS -NewFileSystemLabel Windows -Force -Confirm:$false | Out-Null
    $target = Get-Partition -DriveLetter $letter
    if ($target.Guid -ne $partitionId -or $target.Offset -ne $partitionOffset -or $target.PartitionNumber -ne 36) {
        throw 'Windows partition identity changed unexpectedly'
    }
    'FORMAT_COMPLETE'
    & dism.exe /English /Apply-Image "/ImageFile:$wim" /Index:3 "/ApplyDir:$root" "/LogPath:$runDirectory\dism-apply.log"
    if ($LASTEXITCODE -ne 0) { throw "DISM Apply-Image exit $LASTEXITCODE" }
    'WIM_APPLIED'
    & dism.exe /English "/Image:$root" /Add-Driver "/Driver:$driverRoot" /Recurse "/LogPath:$runDirectory\dism-drivers.log"
    if ($LASTEXITCODE -ne 0) { throw "DISM Add-Driver exit $LASTEXITCODE" }
    'DRIVERS_STAGED'

    $mount = "ElishRedeploy_$PID"
    $hive = Join-Path $root 'Windows\System32\config\SYSTEM'
    & reg.exe load "HKLM\$mount" $hive
    if ($LASTEXITCODE -ne 0) { throw 'SYSTEM load failed' }
    try {
        $select = $registry.OpenSubKey("$mount\Select")
        try { $ids = @($select.GetValue('Default'),$select.GetValue('Current')) | Where-Object { $_ -gt 0 } | Sort-Object -Unique }
        finally { $select.Dispose() }
        if (-not $ids) { throw 'No Windows control set found' }
        foreach ($id in $ids) {
            $control = "$mount\ControlSet{0:D3}" -f $id
            $pep = $registry.OpenSubKey("$control\Services\qcpep",$true)
            if (-not $pep) { throw 'qcpep service not registered' }
            try {
                $start = $pep.GetValue('Start')
                if ($start -ne 0 -and $start -ne 4) { throw "Unexpected qcpep start: $start" }
                $pep.SetValue('Start',4,'DWord')
                if ($pep.GetValue('Start') -ne 4) { throw 'qcpep verification failed' }
            } finally { $pep.Dispose() }
            $crash = $registry.OpenSubKey("$control\Control\CrashControl",$true)
            try {
                $settings = @{CrashDumpEnabled=1;FilterPages=1;AutoReboot=0}
                foreach ($entry in $settings.GetEnumerator()) {
                    $crash.SetValue($entry.Key,$entry.Value,'DWord')
                    if ($crash.GetValue($entry.Key) -ne $entry.Value) { throw "CrashControl verification failed: $($entry.Key)" }
                }
            } finally { $crash.Dispose() }
        }
    } finally {
        & reg.exe unload "HKLM\$mount"
        if ($LASTEXITCODE -ne 0) { throw 'SYSTEM unload failed' }
    }
    if (-not (Test-Path -LiteralPath (Join-Path $root 'Windows\System32\winload.efi'))) { throw 'New Windows loader missing' }
    'WINDOWS_REDEPLOYED_EFI_UNTOUCHED'
} catch {
    "REDEPLOY_FAILED $($_.Exception.Message)"
    throw
} finally { Stop-Transcript | Out-Null }
