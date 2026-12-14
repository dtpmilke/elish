$top = Get-Process | Sort-Object CPU -Descending | Select-Object -First 10 Id, ProcessName, CPU, @{N='WS_MB';E={[math]::Round($_.WorkingSet64/1MB,1)}}
$top | Format-Table -AutoSize | Out-String | Write-Host

Write-Host "--- DWM & Shell Thread Counts ---"
Get-Process dwm, explorer, ShellHost, StartMenuExperienceHost, TextInputHost -ErrorAction SilentlyContinue | Select-Object Name, Id, Handles, @{N='Threads';E={$_.Threads.Count}}, @{N='CPU_s';E={[math]::Round($_.CPU,1)}} | Format-Table -AutoSize | Out-String | Write-Host
