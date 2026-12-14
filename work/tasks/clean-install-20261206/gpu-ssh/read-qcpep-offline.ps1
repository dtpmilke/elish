$ErrorActionPreference = 'Stop'
$log = Join-Path $PSScriptRoot 'offline-qcpep-readback.txt'
$added = $false
$root = $null
Start-Transcript -LiteralPath $log -Force | Out-Null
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
    $hive = Join-Path $root 'Windows\System32\config\SYSTEM'
    $query = "import sys; from Registry import Registry; r=Registry.Registry(sys.argv[1]); k=r.open(r'ControlSet001\Services\qcpep'); print('QCPEP_READBACK='+str(k.value('Start').value())); print('QCPEP_EPM_READBACK='+str(k.subkey('Parameters').value('EnableProcessorManagement').value()))"
    & 'C:\Python313\python.exe' -c $query $hive
    if ($LASTEXITCODE) { throw 'Offline readback failed.' }
    $path = Join-Path $root 'Windows\System32\DriverStore\FileRepository\qcpep.wd8250.inf_arm64_5946bbfc6d49db89\qcpep8250.sys'
    "QCPEP_FILE_READBACK=$((Get-FileHash -LiteralPath $path).Hash)"
} finally {
    if ($added -and $root) { Remove-PartitionAccessPath -DiskNumber $part.DiskNumber -PartitionNumber $part.PartitionNumber -AccessPath $root }
    Stop-Transcript | Out-Null
}
