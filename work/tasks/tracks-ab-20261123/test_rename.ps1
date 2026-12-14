$path = 'C:\Windows\System32\DriverStore\FileRepository\qcdx8250.inf_arm64_a5505ccbf9897acf\qcdxkm8250.sys'
$bak = 'C:\Windows\System32\DriverStore\FileRepository\qcdx8250.inf_arm64_a5505ccbf9897acf\qcdxkm8250.sys.tmp'

try {
    Rename-Item -Path $path -NewName 'qcdxkm8250.sys.tmp' -ErrorAction Stop
    Rename-Item -Path $bak -NewName 'qcdxkm8250.sys' -ErrorAction Stop
    "CAN_RENAME_LIVE"
} catch {
    "LOCK_ERROR: $($_.Exception.Message)"
}
