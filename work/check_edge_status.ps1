# Check Edge processes and commandlines
$edgeProcs = Get-CimInstance Win32_Process -Filter "Name = 'msedge.exe'"
Write-Output "=== Edge Processes ==="
$edgeProcs | Select-Object ProcessId, CommandLine | Format-Table -Wrap -AutoSize | Out-String | Write-Output

# Check Crashpad reports
$crashDir = "C:\Users\user\AppData\Local\Microsoft\Edge\User Data\Crashpad\reports"
if (Test-Path $crashDir) {
    Write-Output "=== Edge Crash Dumps ==="
    Get-ChildItem $crashDir | Select-Object Name, Length, LastWriteTime | Format-Table -AutoSize | Out-String | Write-Output
} else {
    Write-Output "Crashpad directory not found"
}

# Check Local State experiments
$lsPath = "C:\Users\user\AppData\Local\Microsoft\Edge\User Data\Local State"
if (Test-Path $lsPath) {
    $ls = Get-Content $lsPath -Raw | ConvertFrom-Json
    Write-Output "=== Local State Experiments & Crash Streak ==="
    [ordered]@{
        variations_crash_streak = $ls.variations_crash_streak
        experiments = $ls.browser.enabled_labs_experiments
    } | Format-List | Out-String | Write-Output
}
