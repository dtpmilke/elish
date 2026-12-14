$ErrorActionPreference = 'Stop'
$part = Get-Partition -DriveLetter G
$disk = Get-Disk -Number $part.DiskNumber
if ($disk.FriendlyName -ne 'Qualcomm MMC Storage' -or $disk.Size -ne 125501964288 -or
    $disk.BusType -ne 'USB' -or $part.PartitionNumber -ne 36 -or $part.Size -ne 70472675328) {
    throw 'Unexpected G: target'
}
$debugger = 'C:\Program Files (x86)\Windows Kits\10\Debuggers\x64\cdb.exe'
$log = Join-Path $PSScriptRoot 'pagefile-windbg.log'
$symbols = Join-Path $PSScriptRoot 'symbols'
& $debugger -z 'G:\pagefile.sys' -y "srv*$symbols*https://msdl.microsoft.com/download/symbols" -loga $log -c 'lmvm nt; lmvm win32kfull; q'
exit $LASTEXITCODE
