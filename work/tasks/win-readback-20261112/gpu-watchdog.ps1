# gpu-watchdog.ps1 — сторож (задача планировщика elish-gpu-wd, SYSTEM, при запуске системы).
# 1) Всегда ставит QCDX Start=4 (на случай, если кто-то оставил 3) — следующая загрузка без qcdx.
# 2) Если взведён (C:\elish\gpu\armed) и через 10 минут нет C:\elish\gpu\gpu-ok (его создаёт человек, увидев картинку:
#    `New-Item C:\elish\gpu\gpu-ok`), — отключает GPU0 (pnputil /disable-device), снимает флаг и перезагружает.
#    Так «чёрный экран, но SSH жив» сам вернётся к BasicDisplay; полное зависание лечит перезагрузка + п.1.
$ErrorActionPreference = 'Continue'
$d = 'C:\elish\gpu'; New-Item -ItemType Directory -Force $d | Out-Null
Set-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Services\QCDX' Start 4 -EA SilentlyContinue
"$(Get-Date -f s) boot: QCDX Start=4" | Add-Content "$d\log.txt"
for ($i = 0; $i -lt 60; $i++) {               # 60 x 10 с = 10 мин; armed может появиться позже (gpu-arm.ps1)
  Start-Sleep 10
  if (-not (Test-Path "$d\armed")) { continue }
  if (Test-Path "$d\gpu-ok") { "$(Get-Date -f s) gpu-ok — сторож отдыхает" | Add-Content "$d\log.txt"; exit 0 }
  $t = (Get-Item "$d\armed").LastWriteTime
  if ((Get-Date) - $t -gt [TimeSpan]::FromMinutes(10)) {
    "$(Get-Date -f s) нет gpu-ok через 10 мин после arm — откат" | Add-Content "$d\log.txt"
    Get-PnpDevice | ? { $_.InstanceId -like '*DEV_253A*' } | % { pnputil /disable-device "$($_.InstanceId)" | Add-Content "$d\log.txt" }
    Remove-Item "$d\armed" -EA SilentlyContinue
    shutdown /r /t 30 /c "elish-gpu watchdog"
    exit 1
  }
  $i = 0                                      # взведён — ждём дальше без ограничения цикла
}
