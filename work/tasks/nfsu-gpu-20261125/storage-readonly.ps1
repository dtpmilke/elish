$ErrorActionPreference = 'Stop'
if ($env:COMPUTERNAME -ne 'REDACTED') { throw 'Unexpected Windows host' }
$disk = [IO.DriveInfo]::new('C')
"C_TOTAL_GIB={0:F2} C_USED_GIB={1:F2} C_FREE_GIB={2:F2}" -f ($disk.TotalSize/1GB), (($disk.TotalSize-$disk.TotalFreeSpace)/1GB), ($disk.TotalFreeSpace/1GB)

function Get-TreeSize([IO.DirectoryInfo]$Root) {
    $stack = [Collections.Generic.Stack[IO.DirectoryInfo]]::new()
    $stack.Push($Root)
    $bytes = 0L
    $skipped = 0
    while ($stack.Count) {
        $dir = $stack.Pop()
        try {
            foreach ($entry in $dir.EnumerateFileSystemInfos()) {
                if (($entry.Attributes -band [IO.FileAttributes]::ReparsePoint) -or $entry.Name -eq 'secrets') {
                    $skipped++
                } elseif ($entry -is [IO.DirectoryInfo]) {
                    $stack.Push($entry)
                } else {
                    $bytes += $entry.Length
                }
            }
        } catch [UnauthorizedAccessException] { $skipped++ } catch [IO.IOException] { $skipped++ }
    }
    [pscustomobject]@{ Path=$Root.FullName; Bytes=$bytes; Skipped=$skipped }
}

foreach ($base in @('C:\', 'C:\Games', 'C:\Games\FO2-warp-20261125', 'C:\Program Files', 'C:\Program Files (x86)', 'C:\elish', 'C:\Users\user')) {
    if (-not (Test-Path -LiteralPath $base)) { continue }
    "TOP $base"
    Get-ChildItem -LiteralPath $base -Force | ForEach-Object {
        if (-not ($_.Attributes -band [IO.FileAttributes]::ReparsePoint) -and $_.Name -ne 'secrets') {
            if ($_ -is [IO.DirectoryInfo]) { Get-TreeSize $_ }
            else { [pscustomobject]@{ Path=$_.FullName; Bytes=$_.Length; Skipped=0 } }
        }
    } | Sort-Object Bytes -Descending | Select-Object -First 12 | ForEach-Object {
        "{0,9:F2} GiB  {1} [skipped={2}]" -f ($_.Bytes/1GB), $_.Path, $_.Skipped
    }
}
