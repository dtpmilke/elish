$nvt = 'C:\Windows\System32\drivers\nvtbb.sys'
"NVT SHA1: $((Get-FileHash -Algorithm SHA1 $nvt).Hash) SIG=$((Get-AuthenticodeSignature $nvt).Status)"
Get-PnpDevice -PresentOnly | Where-Object { $_.FriendlyName -match 'Novatek|Adreno|Button|TSENS' } | Select-Object Status, Problem, FriendlyName | Format-Table -AutoSize
'---NVT_LOG---'
Get-Content C:\Windows\nvtbb.log -Tail 8 -EA SilentlyContinue
'---ELISHBL_LOG---'
Get-Content C:\Windows\elishbl.log -Tail 8 -EA SilentlyContinue
'---PID4_DELTA_5S---'
$c1 = (Get-Process -Id 4).CPU
Start-Sleep -Seconds 5
$c2 = (Get-Process -Id 4).CPU
"PID 4 CPU delta over 5s idle: $([math]::Round($c2 - $c1, 3)) s ($([math]::Round(($c2 - $c1)/5*100, 1))% of 1 core)"
'---POWER_BUTTON_POLICY---'
powercfg /qh SCHEME_CURRENT SUB_BUTTONS | Select-String -Pattern 'PBUTTONACTION|Текущий индекс|Current' -Context 0,1
