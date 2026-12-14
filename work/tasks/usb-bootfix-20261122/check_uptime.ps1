Write-Output ("SYS_TIME=" + (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'))
Write-Output ("UPTIME_SEC=" + [math]::Round([Environment]::TickCount64 / 1000.0, 1))
Get-Service QCDX, sshd -EA SilentlyContinue | Select-Object Name, Status | Format-Table -AutoSize | Out-String | Write-Output
Get-Process -Name dwm, explorer -EA SilentlyContinue |
    Select-Object Name, Id, Responding, @{N='CPU';E={[math]::Round($_.CPU, 2)}}, @{N='WS_MB';E={[math]::Round($_.WorkingSet64 / 1MB, 1)}} |
    Format-Table -AutoSize | Out-String | Write-Output
Write-Output "--- NVTBB TAIL 5 ---"
Get-Content 'C:\Windows\nvtbb.log' -Tail 5 -EA SilentlyContinue | Out-String | Write-Output
Write-Output "--- ELISHBL TAIL 5 ---"
Get-Content 'C:\Windows\elishbl.log' -Tail 5 -EA SilentlyContinue | Out-String | Write-Output
Write-Output "STABILITY_OK"
