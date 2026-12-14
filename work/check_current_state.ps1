# check_current_state.ps1
Stop-Process -Name WindowsTerminal -ErrorAction SilentlyContinue

$gpu = Get-CimInstance Win32_Process -Filter "Name = 'msedge.exe'" | Where-Object { $_.CommandLine -match '--type=gpu-process' }
Write-Output "=== GPU Process State ==="
if ($gpu) {
    Write-Output "PID: $($gpu.ProcessId)"
    Write-Output "CommandLine: $($gpu.CommandLine)"
    $crashMatch = [regex]::Match($gpu.CommandLine, '--gpu-recent-crash-count=(\d+)')
    if ($crashMatch.Success) {
        Write-Output "Crash count: $($crashMatch.Groups[1].Value)"
    } else {
        Write-Output "Crash count: 0"
    }
} else {
    Write-Output "No GPU process!"
}

# Check extensions
$extDir = "C:\Users\user\AppData\Local\Microsoft\Edge\User Data\Default\Extensions"
Write-Output "=== Installed Extensions in Default profile ==="
if (Test-Path $extDir) {
    Get-ChildItem $extDir | Select-Object Name | Out-String | Write-Output
} else {
    Write-Output "Extensions folder not found"
}
