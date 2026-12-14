$ErrorActionPreference = 'Stop'
if ($env:COMPUTERNAME -ne 'REDACTED') { throw 'Unexpected Windows host' }
$stage = 'C:\Games\FO2-warp-20261125'
$game = 'C:\Games\FlatOut 2\FlatOut2.exe'
foreach ($path in 'C:\Games', $stage, $game) {
    if ((Get-Item -LiteralPath $path -Force).Attributes -band [IO.FileAttributes]::ReparsePoint) {
        throw "Unexpected reparse point: $path"
    }
}
if (Get-Process -Name 'setup_flatout_2_1.0_(26697)' -ErrorAction SilentlyContinue) { throw 'Installer is running' }
$before = (Get-FileHash -LiteralPath $game).Hash
$expected = [ordered]@{
    'setup_flatout_2_1.0_(26697).exe' = '8656CCC6997ED6B1E0E0DACE7C6A7FB48DAD569F63F66244352DDB2303C8D01B'
    'setup_flatout_2_1.0_(26697)-1.bin' = 'A078DFC184EC6B39942FB3613B946EB247206B095CDBE4DD7CA30906BC466872'
}
$total = 0L
foreach ($name in $expected.Keys) {
    $file = Get-Item -LiteralPath (Join-Path $stage $name) -Force
    if ($file.PSIsContainer -or ($file.Attributes -band [IO.FileAttributes]::ReparsePoint)) { throw "Unexpected item: $name" }
    if ((Get-FileHash -LiteralPath $file.FullName).Hash -ne $expected[$name]) { throw "Source differs: $name" }
    $total += $file.Length
}
foreach ($name in $expected.Keys) { Remove-Item -LiteralPath (Join-Path $stage $name) }
foreach ($name in $expected.Keys) {
    if (Test-Path -LiteralPath (Join-Path $stage $name)) { throw "Installer file not removed: $name" }
}
if ((Get-FileHash -LiteralPath $game).Hash -ne $before) { throw 'FlatOut2.exe unexpectedly changed' }
"CLEANUP_OK FILES=2 REMOVED_BYTES=$total GAME_SHA256_UNCHANGED=$before"
"FREE_GIB={0:F2}" -f ([IO.DriveInfo]::new('C').TotalFreeSpace / 1GB)
