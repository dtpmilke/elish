$drv = 'C:\Windows\System32\DriverStore\FileRepository\qcdx8250.inf_arm64_a5505ccbf9897acf\qcdxkm8250.sys'
"SHA1: $((Get-FileHash -Algorithm SHA1 $drv).Hash)"
"SIG:  $((Get-AuthenticodeSignature $drv).Status)"
"SVC:  $((Get-Service QCDX).Status)"
'---DISPLAY---'
Get-PnpDevice -Class Display | Where-Object { $_.Status -eq 'OK' -or $_.FriendlyName -match '650' } | Select-Object FriendlyName, Status, Problem | Format-Table -AutoSize
'---WIFI_LOG---'
Get-Content C:\Windows\elish-wifi.log -Tail 5
'---DWM---'
Get-Process dwm, explorer -ErrorAction SilentlyContinue | Select-Object ProcessName, Id, Responding, CPU | Format-Table -AutoSize
