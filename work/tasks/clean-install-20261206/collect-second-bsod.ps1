$ErrorActionPreference = 'Stop'
$report = Join-Path $PSScriptRoot 'second-bsod.log'
Start-Transcript -LiteralPath $report -Force | Out-Null
try {
    $disk = @(Get-Disk | Where-Object {
        $_.FriendlyName -eq 'Qualcomm MMC Storage' -and $_.BusType -eq 'USB' -and $_.Size -eq 125501964288
    })
    if ($disk.Count -ne 1) { throw 'Expected one tablet disk' }
    $part = Get-Partition -DiskNumber $disk[0].Number -PartitionNumber 36
    if ($part.Size -ne 70472675328) { throw 'Unexpected Windows partition size' }
    if ($part.DriveLetter -notmatch '^[A-Z]$') {
        $part | Add-PartitionAccessPath -AssignDriveLetter
        $part = Get-Partition -DiskNumber $disk[0].Number -PartitionNumber 36
    }
    if ($part.DriveLetter -notmatch '^[A-Z]$') { throw 'Windows volume has no letter' }
    $windows = "$($part.DriveLetter):\Windows"
    "TABLET_WINDOWS=$windows"
    $root = "$($part.DriveLetter):\"
    $pagingFile = Join-Path $root 'pagefile.sys'
    if (Test-Path -LiteralPath $pagingFile) {
        $stream = [IO.File]::Open($pagingFile, 'Open', 'Read', 'ReadWrite')
        try {
            $header = [byte[]]::new(8192)
            $read = $stream.Read($header, 0, $header.Length)
            if ($read -ge 0x58 -and [Text.Encoding]::ASCII.GetString($header,0,8) -eq 'PAGEDU64') {
                'BUGCHECK=0x{0:X} ARCH=0x{1:X} BUILD={2} PARAMS={3}' -f [BitConverter]::ToUInt32($header,0x38),
                    [BitConverter]::ToUInt32($header,0x30),[BitConverter]::ToUInt32($header,0x0C),
                    ((0x40,0x48,0x50,0x58 | ForEach-Object { '0x{0:X}' -f [BitConverter]::ToUInt64($header,$_) }) -join ' ')
            }
        } finally { $stream.Dispose() }
    }
    foreach ($name in @('DumpStack.log','DumpStack.log.tmp')) {
        $stackLog = Join-Path $root $name
        if (Test-Path -LiteralPath $stackLog) {
            Get-Item -LiteralPath $stackLog -Force | Format-List Name,Length,LastWriteTimeUtc
            $stackBytes = [IO.File]::ReadAllBytes($stackLog)
            $logText = [Text.Encoding]::ASCII.GetString($stackBytes)
            [regex]::Matches($logText, '[ -~]{12,}') |
                ForEach-Object Value | Select-Object -Last 18 |
                ForEach-Object { $_.Substring(0,[Math]::Min(200,$_.Length)) }
        }
    }
    $dumps = @(Get-ChildItem -Path "$windows\Minidump\*.dmp" -ErrorAction SilentlyContinue |
        Sort-Object LastWriteTime -Descending | Select-Object -First 3)
    $dumps | Select-Object Name,Length,LastWriteTime | Format-Table
    foreach ($dump in $dumps) { Copy-Item -LiteralPath $dump.FullName -Destination $PSScriptRoot }
    foreach ($file in @('MEMORY.DMP','System32\winevt\Logs\System.evtx','Panther\setuperr.log')) {
        Get-Item -LiteralPath (Join-Path $windows $file) -ErrorAction SilentlyContinue |
            Select-Object Name,Length,LastWriteTime
    }
    $systemLog = Join-Path $windows 'System32\winevt\Logs\System.evtx'
    if (Test-Path -LiteralPath $systemLog) {
        Get-WinEvent -FilterHashtable @{Path=$systemLog; Id=41,46,161,1001} -MaxEvents 15 -ErrorAction SilentlyContinue |
            ForEach-Object {
                $eventText = ($_.Properties.Value -join ' ')
                '{0} {1} {2} {3}' -f $_.TimeCreated,$_.Id,$_.ProviderName,$eventText.Substring(0,[Math]::Min(450,$eventText.Length))
            }
    }
    $setupErrors = Join-Path $windows 'Panther\setuperr.log'
    if (Test-Path -LiteralPath $setupErrors) { Get-Content -LiteralPath $setupErrors -Tail 8 }
} finally { Stop-Transcript | Out-Null }
