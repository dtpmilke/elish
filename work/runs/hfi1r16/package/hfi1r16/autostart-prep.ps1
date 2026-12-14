# autostart-prep.ps1 -Arm [-Reboot] | -Cancel [-RemoveStartOverride] [-ExpectWatchdogSha1 <sha1>] [-Marker] [-IgnoreStartOverride]
# ЧЕРНОВИК 2026-11-16, НЕ ПРОВЕРЕНО НА УСТРОЙСТВЕ. Запуск по SSH на ЖИВОЙ Windows с Start=4 (обычная загрузка).
# -Arm: проверки (ничего не меняют, кроме удаления устаревших armed/gpu-ok/autostart.once и включения GPU0) -> Start=3 ПОСЛЕДНИМ в try/catch:
#       любое исключение после записи Start=3 => ОТКАТ на Start=4 (+flush, перечитать) и exit 1. qcdx СЕЙЧАС НЕ запускается (restart-device не вызывается).
#       -Reboot: после успешного перечитывания (Start=3) сразу 'shutdown /r /t 3' (чистое, не .reboot); сбой shutdown => откат. Строки для хоста: READY, REBOOT_SCHEDULED.
# -Cancel: Start=4, убрать autostart.once, flush, перечитать. Строки для хоста: 'CANCEL: Start=4', 'FLUSH: ok', 'STARTOVERRIDE: absent'.
#       Коды возврата: 0 всё подтверждено; 1 Start!=4; 3 подключ StartOverride существует (перекрывает Start; снять -RemoveStartOverride); 4 flush не подтверждён.
# StartOverride - ПОДКЛЮЧ службы (data/xe/elish-ssh/startoverride-fix.ps1): -Arm отказывается взводить при его наличии, -Cancel сообщает и (с -RemoveStartOverride) удаляет.
# -Marker: создать autostart.once (нужен только сторожу v2, gpu-watchdog2.ps1; сторож v1 метку не читает).
param([switch]$Arm, [switch]$Cancel, [switch]$Reboot, [string]$ExpectWatchdogSha1 = 'E0ACD585CA7391CDD1A13B983C864621B973380F', [switch]$Marker, [switch]$IgnoreStartOverride, [switch]$RemoveStartOverride)
$ErrorActionPreference = 'Stop'
$svc = 'HKLM:\SYSTEM\CurrentControlSet\Services\QCDX'
$svcSub = 'SYSTEM\CurrentControlSet\Services\QCDX'
$d = 'C:\elish\gpu'
$sys = 'C:\Windows\System32\DriverStore\FileRepository\qcdx8250.inf_arm64_a5505ccbf9897acf\qcdxkm8250.sys'
$SHA_P1V = '3E7E81009ACAC3734811AD84C747D5EFA4E4060E'   # прежняя база (до 17.11)
$SHA_DRV = 'E4013C283B8668E1FF7B0A2E5C6DA8DA13AF2CAF'   # signed r16 retry fix
function L($m) {   # запись в log.txt НИКОГДА не роняет скрипт (файл может держать сторож): одна повторная попытка, потом молча
  $s = "$(Get-Date -f s) autostart-prep: $m"
  try { Add-Content -LiteralPath "$d\log.txt" $s -EA Stop } catch { try { Start-Sleep -Milliseconds 400; Add-Content -LiteralPath "$d\log.txt" $s -EA Stop } catch { } }
  Write-Output $s
}
function GetStart { (Get-ItemProperty $svc).Start }
function FlushAll {   # $true только если сброшены и ключ, и том
  $ok = $true
  try { $k = [Microsoft.Win32.Registry]::LocalMachine.OpenSubKey($svcSub, $true); $k.Flush(); $k.Close() } catch { $ok = $false; L "flush key warn: $($_.Exception.Message)" }
  try { Write-VolumeCache -DriveLetter C } catch { $ok = $false; L "flush volume warn: $($_.Exception.Message)" }
  return $ok
}
function SoInfo {   # подключ StartOverride службы QCDX
  $k = "$svc\StartOverride"
  if (Test-Path -LiteralPath $k) { $i = Get-Item -LiteralPath $k; return ('PRESENT values=' + (($i.GetValueNames() | ForEach-Object { "$_=$($i.GetValue($_))" }) -join ',')) }
  return 'absent'
}
try { New-Item -ItemType Directory -Force $d | Out-Null } catch { }
if ($Arm -eq $Cancel) { throw 'укажите ровно один из ключей: -Arm или -Cancel' }

if ($Cancel) {
  try { Set-ItemProperty $svc Start 4 -Type DWord } catch { L "CANCEL set error: $($_.Exception.Message)" }
  Remove-Item -LiteralPath "$d\autostart.once" -EA SilentlyContinue
  if ($RemoveStartOverride -and (Test-Path -LiteralPath "$svc\StartOverride")) {
    try { Remove-Item -LiteralPath "$svc\StartOverride" -Recurse -Force; L 'StartOverride удалён' } catch { L "StartOverride remove error: $($_.Exception.Message)" }
  }
  $f = FlushAll
  $s = GetStart; $so = SoInfo
  L "CANCEL: Start=$s"
  L ("FLUSH: " + $(if ($f) { 'ok' } else { 'warn' }))
  L "STARTOVERRIDE: $so"
  if ($s -ne 4) { exit 1 }
  if ($so -ne 'absent') { exit 3 }
  if (-not $f) { exit 4 }
  exit 0
}

# ---- ARM: проверки (Start остаётся 4) ----
$s0 = GetStart
if ($s0 -ne 4) { throw "до взвода ожидается Start=4, сейчас $s0 (возможно протёк прошлый автостарт: сначала -Cancel и перечитать)" }
$so0 = SoInfo
L "StartOverride: $so0"
if (($so0 -ne 'absent') -and (-not $IgnoreStartOverride)) { throw "у службы QCDX есть подключ StartOverride ($so0): он перекрывает Start. Разобрать до взвода (-IgnoreStartOverride - только осознанно)" }
if ((Get-FileHash -Algorithm SHA256 -LiteralPath $sys).Hash -ne 'dde785bc8eb26de4a57b6856cf3c8a87af8cfd9630a3d047ea0515c3f9878ee1') { throw 'Installed r16 SHA256 mismatch' }
$h = (Get-FileHash -Algorithm SHA1 -LiteralPath $sys).Hash
if ($h -ne $SHA_DRV) { throw "qcdx в DriverStore не соответствует выбранному прогону: $h" }
$task = Get-ScheduledTask -TaskName elish-gpu-wd -EA SilentlyContinue
if (-not $task -or $task.State -eq 'Disabled') { throw 'задача elish-gpu-wd отсутствует или выключена' }
$wd = (Get-FileHash -Algorithm SHA1 -LiteralPath "$d\gpu-watchdog.ps1").Hash
if ($wd -ne $ExpectWatchdogSha1) { throw "сторож другой версии ($wd), ожидали $ExpectWatchdogSha1" }
foreach ($f in 'armed', 'gpu-ok', 'autostart.once') {   # устаревшие отметки: armed без gpu-ok => сторож v1 отключит GPU0 и перезагрузит
  $p = "$d\$f"
  if (Test-Path -LiteralPath $p) { L "устаревшая отметка $f (LastWrite $((Get-Item -LiteralPath $p).LastWriteTime.ToString('s'))) удалена"; Remove-Item -LiteralPath $p -Force }
}
$live = @(Get-PnpDevice -EA SilentlyContinue | Where-Object { $_.InstanceId -like '*DEV_253A*' -and $_.Status -ne 'Unknown' })
if ($live.Count -eq 0) { throw 'нет живого узла DEV_253A (образ без GPU0?)' }
foreach ($n in $live) {
  $pc = (Get-PnpDeviceProperty -InstanceId $n.InstanceId -KeyName DEVPKEY_Device_ProblemCode -EA SilentlyContinue).Data
  L "GPU0 $($n.InstanceId) status=$($n.Status) problem=$pc"
  if ($pc -eq 22) {   # CM_PROB_DISABLED: прошлый откат сторожа оставил узел выключенным; включаем ПОКА Start=4 (qcdx не стартует)
    pnputil /enable-device "$($n.InstanceId)" | Out-Null
    $pc2 = (Get-PnpDeviceProperty -InstanceId $n.InstanceId -KeyName DEVPKEY_Device_ProblemCode -EA SilentlyContinue).Data
    L "enable-device -> problem=$pc2 (ожидается 32 = DISABLED_SERVICE при Start=4)"
  }
}
if ($Marker) { Set-Content -LiteralPath "$d\autostart.once" (Get-Date -f s) }

# ---- ARM: запись Start=3 и всё после неё - только в try/catch с откатом на Start=4 ----
try {
  Set-ItemProperty $svc Start 3 -Type DWord        # ПОСЛЕДНЕЕ изменение
  $f = FlushAll
  $s1 = GetStart
  L "ARM: Start=$s1 (r16 $h, сторож $wd, flush=$f)"
  if (-not $f) { throw "FWT3 arm flush failed" }
  if ($s1 -ne 3) { throw 'Start не равен 3 после записи' }
  Write-Output 'READY'
  if ($Reboot) {
    $out = (cmd.exe /c 'shutdown.exe /r /t 3 /c "elish autostart" 2>&1' | Out-String)
    if ($LASTEXITCODE -ne 0) { throw "shutdown rc=$LASTEXITCODE $out" }
    L 'REBOOT_SCHEDULED (shutdown /r /t 3)'
  } else {
    L 'READY: перезагрузка НЕ запрошена (-Reboot не указан): Start=3 на живой системе - немедленно shutdown /r или -Cancel'
  }
}
catch {
  L "ARM ERROR: $($_.Exception.Message) - откат на Start=4"
  try { Set-ItemProperty $svc Start 4 -Type DWord } catch { L "ROLLBACK set error: $($_.Exception.Message)" }
  [void](FlushAll)
  try { cmd.exe /c 'shutdown.exe /a >nul 2>&1' | Out-Null } catch { }
  $s2 = '?'; try { $s2 = GetStart } catch { }
  L "ROLLBACK: Start=$s2"
  exit 1
}
