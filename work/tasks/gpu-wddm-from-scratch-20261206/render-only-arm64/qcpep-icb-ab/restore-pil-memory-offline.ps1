param([ValidateSet('MemoryReturn','Venus','Pgcm')][string]$Trial = 'MemoryReturn', [string]$VenusBackupHash,
      [string]$PgcmBackupHash)

$ErrorActionPreference = 'Stop'
$venus = $Trial -eq 'Venus'
$pgcm = $Trial -eq 'Pgcm'
if ($pgcm) {
    $backupName = 'Elish-SYSTEM-before-pil-pgcm-20261208.hiv'
    $expectedHash = $PgcmBackupHash
} elseif ($venus) {
    $backupName = 'Elish-SYSTEM-before-pil-venus-20261208.hiv'
    $expectedHash = $VenusBackupHash
} else {
    $backupName = 'Elish-SYSTEM-before-pil-memory-20261208.hiv'
    $expectedHash = 'ECD4471AF84A15B5A2A78F78DA6868317605EB0E940E3AB6A5EABC4A17DB0D72'
}
$backup = Join-Path $PSScriptRoot $backupName
if ($expectedHash -notmatch '^[0-9A-F]{64}$' -or (Get-FileHash -LiteralPath $backup).Hash -ne $expectedHash) {
    throw 'Expected host SYSTEM backup is missing or changed.'
}
$disks = @(Get-Disk | Where-Object { $_.FriendlyName -eq 'Qualcomm MMC Storage' -and $_.BusType -eq 'USB' -and $_.Size -eq 125501964288 })
if ($disks.Count -ne 1) { throw 'Tablet Mass Storage disk not found.' }
$part = Get-Partition -DiskNumber $disks[0].Number -PartitionNumber 36
if ($part.Guid -ne '{623aefc2-9ee1-42d3-a1d3-14dbbdfff38c}' -or $part.Size -ne 70472675328) { throw 'Unexpected Windows partition.' }

$hiveName = 'ElishPilMemoryOffline20261208'
$mount = $null
$added = $false
$loaded = $false
$root = $null
try {
    if (![char]::IsLetter($part.DriveLetter)) {
        Add-PartitionAccessPath -DiskNumber $part.DiskNumber -PartitionNumber 36 -AssignDriveLetter
        $added = $true
        $part = Get-Partition -DiskNumber $part.DiskNumber -PartitionNumber 36
    }
    $mount = "$($part.DriveLetter):\"
    $win = Join-Path $mount Windows
    $hive = Join-Path $win 'System32\config\SYSTEM'
    for ($item = Get-Item -LiteralPath $hive; $item -and $item.FullName.Length -ge $win.Length; $item = $(if ($item -is [IO.FileInfo]) { $item.Directory } else { $item.Parent })) {
        if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw "Unexpected reparse point $($item.FullName)" }
    }
    & reg.exe load "HKLM\$hiveName" $hive
    if ($LASTEXITCODE -ne 0) { throw 'Unable to load tablet SYSTEM.' }
    $loaded = $true
    $root = [Microsoft.Win32.Registry]::LocalMachine.OpenSubKey($hiveName, $true)
    $select = $root.OpenSubKey('Select')
    try { $sets = @($select.GetValue('Current'), $select.GetValue('Default') | Sort-Object -Unique) }
    finally { $select.Dispose() }
    foreach ($number in $sets) {
        if ($number -isnot [int] -or $number -lt 1 -or $number -gt 999) { throw 'Unexpected control set.' }
        $subkey = if ($pgcm) { 'PGCM' } elseif ($venus) { 'SubsystemLoad\VENUS' } else { 'PilConfig' }
        $keyPath = 'ControlSet{0:000}\Enum\ACPI\QCOM251B\2&DABA3FF&0\Device Parameters\{1}' -f $number, $subkey
        $node = $root.OpenSubKey($keyPath, $true)
        if (!$node) { throw "Missing $keyPath" }
        try {
            if ($pgcm) {
                if ($node.GetValueKind('Size') -ne 'DWord' -or ($node.GetValue('BaseAddress') -band 0xffffffffL) -ne 0x8bd80000L) {
                    throw 'Unexpected PGCM configuration.'
                }
                if ($node.GetValue('Size') -eq 0x02280000) {
                    $node.SetValue('Size', 0x0e780000, [Microsoft.Win32.RegistryValueKind]::DWord)
                    $node.Flush()
                }
                if ($node.GetValue('Size') -ne 0x0e780000) { throw 'PGCM size restore readback failed.' }
                continue
            }
            if ($venus) {
                $name = 'MemoryAddress'
                $baseline = [uint32]0x96e00000L
                $trialAddress = [uint32]0x86e00000L
                if ($node.GetValueKind($name) -ne 'DWord' -or $node.GetValue('MemoryReservation') -ne 0x500000) { throw 'Unexpected VENUS configuration.' }
                $current = $node.GetValue($name) -band 0xffffffffL
                if ($current -eq $trialAddress) {
                    $node.SetValue($name, [BitConverter]::ToInt32([BitConverter]::GetBytes($baseline), 0), [Microsoft.Win32.RegistryValueKind]::DWord)
                    $node.Flush()
                }
                if (($node.GetValue($name) -band 0xffffffffL) -ne $baseline) { throw 'VENUS address restore readback failed.' }
                continue
            }
            $name = 'DoNotReturnMemoryToHLOS'
            if ($node.GetValueNames() -contains $name) {
                if ($node.GetValueKind($name) -ne 'DWord' -or $node.GetValue($name) -ne 1) { throw 'Unexpected experiment value.' }
                $node.DeleteValue($name)
                $node.Flush()
            }
            if ($node.GetValueNames() -contains $name) { throw 'Offline registry readback failed.' }
        } finally { $node.Dispose() }
    }
} finally {
    try {
        if ($root) { $root.Dispose() }
        if ($loaded) {
            & reg.exe unload "HKLM\$hiveName"
            if ($LASTEXITCODE -ne 0) { throw 'Unable to unload tablet SYSTEM.' }
            Write-VolumeCache -DriveLetter $part.DriveLetter
        }
    } finally {
        if ($added -and $mount) { Remove-PartitionAccessPath -DiskNumber $part.DiskNumber -PartitionNumber 36 -AccessPath $mount }
    }
}
if ($pgcm) { 'OFFLINE_PGCM_RESTORED=0x0E780000' }
elseif ($venus) { 'OFFLINE_VENUS_RESTORED=0x96E00000' }
else { 'OFFLINE_RESTORED_ORIGINAL_ABSENCE' }
