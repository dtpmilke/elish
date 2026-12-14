$s = Test-Path "S:\EFI\Microsoft\Boot\BCD"
Write-Output "S:\EFI\Microsoft\Boot\BCD exists: $s"
if (-not $s) {
    # Check what volumes are mounted
    Get-Volume | Select-Object DriveLetter, FileSystemLabel, FileSystem, SizeRemaining | Format-Table -AutoSize
}
