# Свежий kd: стоп старого, ротация лога, чистый in.txt, запуск kdwrap скрытым окном
Get-Process kd -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep -Milliseconds 500
$stamp = Get-Date -Format "yyyyMMdd-HHmm"
if (Test-Path C:\kd\out.log) { Move-Item C:\kd\out.log "C:\kd\log\out-$stamp.log" -Force }
if (Test-Path C:\kd\in.txt) { Remove-Item C:\kd\in.txt -Force }
Start-Process powershell -ArgumentList '-NoProfile -ExecutionPolicy Bypass -File C:\elish-pc\tools\kd\kdwrap.ps1' -WindowStyle Hidden
"kd fresh started, log rotated to out-$stamp.log"
