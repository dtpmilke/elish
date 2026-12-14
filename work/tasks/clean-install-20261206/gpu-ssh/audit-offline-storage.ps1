$ErrorActionPreference = 'Stop'
$log = Join-Path $PSScriptRoot 'offline-storage.txt'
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
    "FREE_BYTES=$($vol.SizeRemaining)"
    Get-ChildItem -LiteralPath $root -Force -File |
        Sort-Object Length -Descending | Select-Object -First 12 Name,Length |
        Format-Table -AutoSize
    $paths = @(
        'Windows\MEMORY.DMP','Windows\Temp','Windows\SoftwareDistribution\Download',
        'Windows\LiveKernelReports','Windows\Minidump','Windows.old','$WINDOWS.~BT',
        '$Recycle.Bin','Users\localuser\AppData\Local\Temp','Users\localuser\Downloads',
        'Users\localuser\Desktop','elish','elish-hardware-audit'
    )
    foreach ($relative in $paths) {
        $path = Join-Path $root $relative
        $item = Get-Item -LiteralPath $path -Force -ErrorAction SilentlyContinue
        if (-not $item -or ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) { continue }
        if (-not $item.PSIsContainer) {
            "BYTES=$($item.Length) PATH=$relative"
            continue
        }
        $files = @(Get-ChildItem -LiteralPath $path -File -Force -Recurse -ErrorAction SilentlyContinue)
        $sum = ($files | Measure-Object -Property Length -Sum).Sum
        "BYTES=$([int64]$sum) PATH=$relative"
        $files | Where-Object Length -ge 100MB | Sort-Object Length -Descending |
            Select-Object -First 8 Length,FullName | Format-Table -AutoSize
    }
} finally {
    if ($added -and $root) { Remove-PartitionAccessPath -DiskNumber $part.DiskNumber -PartitionNumber $part.PartitionNumber -AccessPath $root }
    Stop-Transcript | Out-Null
}
