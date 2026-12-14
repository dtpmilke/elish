'===TOP_CPU==='
Get-Process | Sort-Object CPU -Descending | Select-Object -First 8 ProcessName, Id, @{N='CPU_s';E={[math]::Round($_.CPU,1)}}, @{N='MB';E={[math]::Round($_.WorkingSet64/1MB,0)}}, Responding | Format-Table -AutoSize
'===TDR_EVENTS==='
Get-WinEvent -FilterHashtable @{LogName='System'; StartTime=(Get-Date).AddMinutes(-10)} -ErrorAction SilentlyContinue | Where-Object { $_.ProviderName -match 'Display|Dxgkrnl|Graphics|qcdx' -or $_.Id -eq 4101 } | Select-Object TimeCreated, Id, ProviderName, Message | Format-List
'===WER_LIVE==='
Get-ChildItem C:\Windows\LiveKernelReports -Recurse -File -ErrorAction SilentlyContinue | Sort-Object LastWriteTime -Descending | Select-Object -First 5 FullName, Length, LastWriteTime | Format-Table -AutoSize
