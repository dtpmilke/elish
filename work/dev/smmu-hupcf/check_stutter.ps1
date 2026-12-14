$r = Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Services\elishtsens\Readings' -EA SilentlyContinue
"ThermState=$($r.ThermState) ThermCap=$($r.ThermCap) Tmax=$([math]::Round($r.ThermTmax/1000,1))C GPU0=$([math]::Round($r.'gpuss-0'/1000,1))C Prime=$([math]::Round($r.'cpu-1-7'/1000,1))C"
'---TOP_CPU---'
Get-Process | Sort-Object CPU -Descending | Select-Object -First 6 ProcessName, Id, @{N='CPU_s';E={[math]::Round($_.CPU,1)}}, @{N='MB';E={[math]::Round($_.WorkingSet64/1MB,0)}} | Format-Table -AutoSize
'---EVENTS_LAST_3M---'
Get-WinEvent -FilterHashtable @{LogName='System'; StartTime=(Get-Date).AddMinutes(-3)} -EA SilentlyContinue | Select-Object TimeCreated, Id, ProviderName, LevelDisplayName | Format-Table -AutoSize
