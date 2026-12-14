Write-Host "=== 1. Checking DirectPlay feature ==="
Get-WindowsOptionalFeature -Online -FeatureName DirectPlay | Select-Object FeatureName, State

Write-Host "=== 2. Recent Application Error events for gta-vc ==="
Get-EventLog -LogName Application -Newest 10 | Where-Object { $_.EntryType -eq 'Error' } | Select-Object -First 3 | Format-List TimeGenerated, Source, Message

Write-Host "=== 3. Testing gta-vc.exe launch in current session ==="
Set-Location "C:\Games\GTAVC\GTA Vice City"
$p = Start-Process -FilePath ".\gta-vc.exe" -PassThru
Start-Sleep -Seconds 3
if ($p.HasExited) {
    Write-Host "Process exited immediately with ExitCode: $($p.ExitCode)"
} else {
    Write-Host "Process is RUNNING with PID: $($p.Id)"
    Stop-Process -Id $p.Id -Force
}
