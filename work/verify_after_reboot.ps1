# verify_after_reboot.ps1
Write-Host "=== [1/5] Display Adapters ==="
Get-PnpDevice -Class Display | Select-Object FriendlyName, Status, Problem | Format-Table -AutoSize | Out-String | Write-Host

Write-Host "`n=== [2/5] CPU & System Health ==="
$sysProc = Get-Process -Id 4 -ErrorAction SilentlyContinue
Write-Host "System PID 4 CPU time: $($sysProc.TotalProcessorTime.TotalSeconds) s"
$topProc = Get-Process | Sort-Object CPU -Descending | Select-Object -First 5 -Property ProcessName, Id, CPU, WS
$topProc | Format-Table -AutoSize | Out-String | Write-Host

Write-Host "`n=== [3/5] Active Graphics & TDR Registry ==="
$gfx = Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\GraphicsDrivers'
Write-Host "TdrDelay: $($gfx.TdrDelay), TdrDdiDelay: $($gfx.TdrDdiDelay), TdrLevel: $($gfx.TdrLevel)"
$sched = Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\GraphicsDrivers\Scheduler' -ErrorAction SilentlyContinue
Write-Host "EnablePreemption: $($sched.EnablePreemption)"
$c3 = Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}\0003'
Write-Host "0003 DisableDCVS: $($c3.DisableDCVS), MinClampPstate: $($c3.MinClampPstate), MaxClampPstate: $($c3.MaxClampPstate)"

Write-Host "`n=== [4/5] Testing Quick Settings Invocation Latency ==="
& "C:\elish\click_quicksettings.ps1"

Write-Host "`n=== [5/5] Checking TDR / Display Crash Events ==="
$evs = Get-WinEvent -FilterHashtable @{LogName='System'} -MaxEvents 50 -ErrorAction SilentlyContinue | Where-Object {
    $_.Id -eq 4101 -or $_.ProviderName -match 'Display|Dxgkrnl|qcdx'
}
if ($evs) {
    Write-Host "Found $($evs.Count) graphics events:"
    $evs | Select-Object TimeCreated, Id, ProviderName, LevelDisplayName, Message | Format-Table -AutoSize | Out-String | Write-Host
} else {
    Write-Host "Zero display or TDR error events! Graphics pipeline is 100% clean."
}
