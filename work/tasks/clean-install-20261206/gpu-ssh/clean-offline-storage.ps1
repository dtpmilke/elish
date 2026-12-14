$ErrorActionPreference = 'Stop'
$log = Join-Path $PSScriptRoot 'offline-cleanup.txt'
Start-Transcript -LiteralPath $log -Force | Out-Null
$added = $false
$root = $null
try {
    $disk = @(Get-Disk | Where-Object {
        $_.FriendlyName -eq 'Qualcomm MMC Storage' -and $_.BusType -eq 'USB' -and $_.Size -eq 125501964288
    })
    if ($disk.Count -ne 1) { throw 'Tablet disk not found in Mass Storage.' }
    $part = Get-Partition -DiskNumber $disk[0].Number -PartitionNumber 36
    if ($part.Guid -ne '{623aefc2-9ee1-42d3-a1d3-14dbbdfff38c}' -or $part.Size -ne 70472675328) {
        throw 'Unexpected Windows partition identity.'
    }
    if (-not [char]::IsLetter($part.DriveLetter)) {
        Add-PartitionAccessPath -DiskNumber $part.DiskNumber -PartitionNumber $part.PartitionNumber -AssignDriveLetter
        $added = $true
        $part = Get-Partition -DiskNumber $part.DiskNumber -PartitionNumber $part.PartitionNumber
    }
    $root = '{0}:\' -f $part.DriveLetter
    $vol = Get-Volume -DriveLetter $part.DriveLetter
    if ($vol.FileSystem -ne 'NTFS') { throw 'Expected an NTFS Windows partition.' }
    "FREE_BEFORE=$($vol.SizeRemaining)"
    foreach ($parent in 'Windows','Users','Users\localuser','Users\localuser\AppData','Users\localuser\AppData\Local','Users\localuser\AppData\Local\Temp') {
        if ((Get-Item -LiteralPath (Join-Path $root $parent) -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) {
            throw "Unexpected reparse point: $parent"
        }
    }
    $dump = Join-Path $root 'Windows\MEMORY.DMP'
    if (Test-Path -LiteralPath $dump -PathType Leaf) {
        $item = Get-Item -LiteralPath $dump -Force
        if ($item.Length -ne 1620791962 -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
            throw 'The Windows dump changed since the audit.'
        }
        $archive = Join-Path $PSScriptRoot ('pre-qcpep-{0:yyyyMMdd-HHmmss}.dmp' -f $item.LastWriteTime)
        if (-not (Test-Path -LiteralPath $archive)) {
            $partial = "$archive.partial"
            Copy-Item -LiteralPath $dump -Destination $partial
            if ((Get-Item -LiteralPath $partial).Length -ne $item.Length) { throw 'Incomplete dump copy.' }
            if ((Get-FileHash -LiteralPath $partial).Hash -ne (Get-FileHash -LiteralPath $dump).Hash) { throw 'Dump hash mismatch.' }
            Move-Item -LiteralPath $partial -Destination $archive
        } elseif ((Get-FileHash -LiteralPath $archive).Hash -ne (Get-FileHash -LiteralPath $dump).Hash) {
            throw 'Existing archive hash mismatch.'
        }
        "DUMP_ARCHIVED=$archive"
        Remove-Item -LiteralPath $dump -Force
        "DUMP_REMOVED_BYTES=$($item.Length)"
    }
    $tmp = Join-Path $root 'Users\localuser\AppData\Local\Temp\wct1904.tmp'
    if (Test-Path -LiteralPath $tmp -PathType Leaf) {
        $item = Get-Item -LiteralPath $tmp -Force
        if ($item.Length -eq 145027984 -and -not ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) {
            Remove-Item -LiteralPath $tmp -Force
            "TEMP_REMOVED_BYTES=$($item.Length)"
        }
    }
    "FREE_AFTER=$((Get-Volume -DriveLetter $part.DriveLetter).SizeRemaining)"
} finally {
    if ($added -and $root) { Remove-PartitionAccessPath -DiskNumber $part.DiskNumber -PartitionNumber $part.PartitionNumber -AccessPath $root }
    Stop-Transcript | Out-Null
}
