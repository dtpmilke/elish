# diagnose_edge_reload_crash.ps1
Write-Host "=== [1/4] SYSTEM EVENT LOG (Graphics / Dxgkrnl / TDR / Hardware) ==="
Get-WinEvent -FilterHashtable @{LogName='System'; StartTime=(Get-Date).AddMinutes(-5)} -ErrorAction SilentlyContinue |
    Where-Object { $_.LevelDisplayName -match 'Ошиб|Error|Критич|Предупр|Warning' -or $_.Id -eq 4101 -or $_.ProviderName -match 'Display|Dxgkrnl|qcdx' } |
    Select-Object TimeCreated, Id, ProviderName, LevelDisplayName, Message | Format-Table -AutoSize | Out-String | Write-Host

Write-Host "`n=== [2/4] APPLICATION EVENT LOG (Edge / DWM / App Crash) ==="
Get-WinEvent -FilterHashtable @{LogName='Application'; StartTime=(Get-Date).AddMinutes(-5)} -ErrorAction SilentlyContinue |
    Where-Object { $_.LevelDisplayName -match 'Ошиб|Error|Критич|Предупр|Warning' -or $_.ProviderName -match 'Edge|Windows Error Reporting' } |
    Select-Object TimeCreated, Id, ProviderName, LevelDisplayName, Message | Format-Table -AutoSize | Out-String | Write-Host

Write-Host "`n=== [3/4] CURRENT EDGE GPU PROCESS ==="
$gpu = Get-CimInstance Win32_Process -Filter "Name = 'msedge.exe'" | Where-Object { $_.CommandLine -match '--type=gpu-process' }
if ($gpu) {
    Write-Host "Edge GPU PID: $($gpu.ProcessId)"
    Write-Host "CommandLine: $($gpu.CommandLine)"
} else {
    Write-Host "No GPU process found! Edge processes count: $((Get-Process -Name 'msedge' -ErrorAction SilentlyContinue).Count)"
}

Write-Host "`n=== [4/4] D3D DEVICE REMOVAL / RESET CHECK ==="
# Check DXGI / D3D events
Get-WinEvent -ListProvider *DirectX* -ErrorAction SilentlyContinue | Out-Null
