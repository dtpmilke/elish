# gpu-watchdog2.ps1 - ОПЦИОНАЛЬНЫЙ вариант сторожа (замена C:\elish\gpu\gpu-watchdog.ps1, бэкап v1 = e0acd585). ЧЕРНОВИК 2026-11-16, НЕ ПРОВЕРЕНО НА УСТРОЙСТВЕ.
# Нужен только если в пробном автостарте сторож v1 выставил Start=4 РАНЬШЕ, чем PnP загрузил qcdx (см. PLAN.md п.2.3). Отличия от v1:
#  1) при наличии C:\elish\gpu\autostart.once Start НЕ трогается, пока qcdx не замечен в RUNNING (или 240 с); затем Start=4, flush, перечитать, и только потом метка переименовывается (если запись Start=4 не дошла до диска, метка остаётся = состояние согласовано);
#  2) gpu-ok считается только если он новее времени загрузки (устаревший gpu-ok не выключает защиту молча);
#  3) каждый шаг пишется в log.txt (кто был первым: PnP или сторож).
$ErrorActionPreference = 'Continue'
$d = 'C:\elish\gpu'
$svcSub = 'SYSTEM\CurrentControlSet\Services\QCDX'
New-Item -ItemType Directory -Force $d | Out-Null
function Log($m) { "$(Get-Date -f s) $m" | Add-Content -LiteralPath "$d\log.txt" }
function QcdxRunning { ((sc.exe query QCDX 2>&1) | Out-String) -match 'STATE\s*:\s*4' }
function SetStart4([string]$why) {
  Set-ItemProperty "HKLM:\$svcSub" Start 4 -EA SilentlyContinue
  try { $k = [Microsoft.Win32.Registry]::LocalMachine.OpenSubKey($svcSub, $true); $k.Flush(); $k.Close() } catch { }
  try { Write-VolumeCache -DriveLetter C } catch { }
  $v = (Get-ItemProperty "HKLM:\$svcSub").Start
  Log "boot: QCDX Start=4 ($why) readback=$v"
  return ($v -eq 4)
}
$boot = (Get-CimInstance Win32_OperatingSystem).LastBootUpTime
$once = "$d\autostart.once"
if (Test-Path -LiteralPath $once) {
  Log "autostart.once найден; qcdx_running=$(QcdxRunning) Start=$((Get-ItemProperty "HKLM:\$svcSub").Start) up_s=$([int]((Get-Date) - $boot).TotalSeconds)"
  $t0 = Get-Date; $seen = $false
  while (((Get-Date) - $t0).TotalSeconds -lt 240) { if (QcdxRunning) { $seen = $true; break }; Start-Sleep 2 }
  Log "ожидание qcdx: running=$seen за $([int]((Get-Date) - $t0).TotalSeconds) с"
  if (SetStart4 'автостарт: после загрузки qcdx или по таймауту 240 с') {
    Move-Item -LiteralPath $once -Destination "$d\autostart.consumed-$(Get-Date -f yyyyMMddHHmmss)" -Force
    Log 'autostart.once съеден'
  }
} else {
  [void](SetStart4 'обычная загрузка, метки нет')
}
for ($i = 0; $i -lt 60; $i++) {               # дальше как v1: до 10 мин ждём, пока кто-то взведёт armed
  Start-Sleep 10
  if (-not (Test-Path "$d\armed")) { continue }
  if ((Test-Path "$d\gpu-ok") -and ((Get-Item "$d\gpu-ok").LastWriteTime -gt $boot)) { Log 'gpu-ok (свежий) - сторож отдыхает'; exit 0 }
  $t = (Get-Item "$d\armed").LastWriteTime
  if ((Get-Date) - $t -gt [TimeSpan]::FromMinutes(10)) {
    Log 'нет свежего gpu-ok через 10 мин после armed - откат'
    Get-PnpDevice | Where-Object { $_.InstanceId -like '*DEV_253A*' } | ForEach-Object { pnputil /disable-device "$($_.InstanceId)" | Add-Content "$d\log.txt" }
    Remove-Item "$d\armed" -EA SilentlyContinue
    shutdown /r /t 30 /c "elish-gpu watchdog"
    exit 1
  }
  $i = 0
}
