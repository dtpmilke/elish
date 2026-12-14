Write-Host "=== Task run_vc info ==="
Get-ScheduledTask -TaskName 'run_vc' | Format-List State, Actions, Principal
Get-ScheduledTaskInfo -TaskName 'run_vc' | Format-List LastRunTime, LastTaskResult
Write-Host "=== Files in C:\elish ==="
Get-ChildItem C:\elish | Sort-Object LastWriteTime -Descending | Select-Object Name, Length, LastWriteTime -First 15 | Format-Table -AutoSize
Write-Host "=== Test direct run_vc_wrap.cmd from current session (for exit code only) ==="
$p = Start-Process -FilePath "C:\Games\GTAVC\GTA Vice City\gta-vc.exe" -WorkingDirectory "C:\Games\GTAVC\GTA Vice City" -PassThru
Start-Sleep -Seconds 3
if ($p.HasExited) {
    Write-Host ("Direct launch EXITED! Code={0} (0x{1:X8})" -f $p.ExitCode, ($p.ExitCode -band 0xFFFFFFFF))
} else {
    Write-Host "Direct launch STILL RUNNING! PID=$($p.Id) RAM=$([math]::Round($p.WorkingSet64/1MB))MB"
    Stop-Process -Id $p.Id -Force -EA SilentlyContinue
}
