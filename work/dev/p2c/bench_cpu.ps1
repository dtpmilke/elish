$sw = [Diagnostics.Stopwatch]::StartNew()
$x = 0; for ($i=0; $i -lt 5000000; $i++) { $x = ($x + $i) -band 0x7fffffff }
$sw.Stop()
"CPU 5M loop: $($sw.ElapsedMilliseconds) ms (x=$x)"
'---TOP_CPU_NOW---'
Get-Process | Sort-Object CPU -Descending | Select-Object -First 8 ProcessName, Id, @{N='CPU_s';E={[math]::Round($_.CPU,1)}}, @{N='MB';E={[math]::Round($_.WorkingSet64/1MB,0)}} | Format-Table -AutoSize
'---EPSS_STATUS---'
Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Services\elishepss\Parameters' | Select-Object Silver, Gold, Prime
Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Services\elishepss\Status' -EA SilentlyContinue
