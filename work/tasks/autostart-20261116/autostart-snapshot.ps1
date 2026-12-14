# autostart-snapshot.ps1 - ТОЛЬКО ЧТЕНИЕ. ЧЕРНОВИК 2026-11-16, НЕ ПРОВЕРЕНО НА УСТРОЙСТВЕ.
# Снимок состояния до/после автостарта qcdx (расширение work/tasks/audit-20261116/CODEX-WATCHDOG.md). Ничего не пишет, не перезапускает.
# Запуск (после scp в C:\elish\pkg): powershell -NoProfile -ExecutionPolicy Bypass -File C:\elish\pkg\autostart-snapshot.ps1
$ErrorActionPreference = 'Continue'
$svcPath = 'HKLM:\SYSTEM\CurrentControlSet\Services\QCDX'
$d = 'C:\elish\gpu'
function H($p) { if (Test-Path -LiteralPath $p) { (Get-FileHash -Algorithm SHA1 -LiteralPath $p).Hash } else { 'MISSING' } }
'== time'
$os = Get-CimInstance Win32_OperatingSystem
$up = [int]((Get-Date) - $os.LastBootUpTime).TotalSeconds
"now=$(Get-Date -f s) boot=$($os.LastBootUpTime.ToString('s')) up_s=$up"
'== QCDX service'
"Start=$((Get-ItemProperty $svcPath).Start)"
# StartOverride - ПОДКЛЮЧ службы (HKLM\...\Services\QCDX\StartOverride, значения вида 0=N), а не значение; перекрывает Start при загрузке
$soKey = "$svcPath\StartOverride"
if (Test-Path -LiteralPath $soKey) { $soItem = Get-Item -LiteralPath $soKey; 'StartOverride: PRESENT ' + (($soItem.GetValueNames() | ForEach-Object { "$_=$($soItem.GetValue($_))" }) -join ',') } else { 'StartOverride: absent' }
sc.exe query QCDX
$sys = 'C:\Windows\System32\DriverStore\FileRepository\qcdx8250.inf_arm64_a5505ccbf9897acf\qcdxkm8250.sys'
'driver_sha1=' + (H $sys) + '   (p1v 3E7E8100..., p1r 4D24049F...)'
'== GPU0 nodes DEV_253A'
Get-PnpDevice -EA SilentlyContinue | Where-Object { $_.InstanceId -like '*DEV_253A*' } | ForEach-Object {
  $cf = (Get-ItemProperty -LiteralPath ('HKLM:\SYSTEM\CurrentControlSet\Enum\' + $_.InstanceId) -EA SilentlyContinue).ConfigFlags
  $pc = (Get-PnpDeviceProperty -InstanceId $_.InstanceId -KeyName DEVPKEY_Device_ProblemCode -EA SilentlyContinue).Data
  '{0} status={1} problem={2} ConfigFlags={3}' -f $_.InstanceId, $_.Status, $pc, $cf
}
'== watchdog task elish-gpu-wd'
$t = Get-ScheduledTask -TaskName elish-gpu-wd -EA SilentlyContinue
if ($t) {
  "state=$($t.State)"
  $t.Actions | ForEach-Object { "action: $($_.Execute) $($_.Arguments)" }
  $t.Triggers | ForEach-Object { "trigger: $($_.CimClass.CimClassName) enabled=$($_.Enabled) delay=$($_.Delay)" }
  Get-ScheduledTaskInfo -TaskName elish-gpu-wd | ForEach-Object { "last_run=$($_.LastRunTime) last_result=$($_.LastTaskResult)" }
} else { 'TASK elish-gpu-wd MISSING' }
'watchdog_sha1=' + (H "$d\gpu-watchdog.ps1") + '   (v1 от 11-12: E0ACD585...)'
'gpu-arm_sha1=' + (H "$d\gpu-arm.ps1") + '   (fixed 11-12: 0917B8A8...)'
'== flags'
foreach ($f in 'armed', 'gpu-ok', 'autostart.once') {
  $p = "$d\$f"
  if (Test-Path -LiteralPath $p) { "$f : LastWrite=$((Get-Item -LiteralPath $p).LastWriteTime.ToString('s')) first_line=$((Get-Content -LiteralPath $p -EA SilentlyContinue | Select-Object -First 1))" } else { "$f : absent" }
}
Get-ChildItem -LiteralPath $d -Filter 'autostart.consumed-*' -EA SilentlyContinue | ForEach-Object { "consumed: $($_.Name)" }
# ловушка v1: armed старше 10 мин и нет gpu-ok => отключение GPU0 и перезагрузка через ~40 с после старта сторожа
if ((Test-Path "$d\armed") -and -not (Test-Path "$d\gpu-ok")) {
  $age = [int]((Get-Date) - (Get-Item "$d\armed").LastWriteTime).TotalMinutes
  if ($age -gt 10) { "!!! V1_TRAP: armed возраст $age мин и нет gpu-ok - сторож v1 отключит GPU0 и перезагрузит при следующем запуске" }
}
'== log.txt tail'
Get-Content -LiteralPath "$d\log.txt" -Tail 30 -EA SilentlyContinue
'== CrashControl / TDR'
Get-ItemProperty HKLM:\SYSTEM\CurrentControlSet\Control\CrashControl | Select-Object AutoReboot, DisplayParameters, CrashDumpEnabled | Format-List
Get-ItemProperty HKLM:\SYSTEM\CurrentControlSet\Control\GraphicsDrivers | Select-Object TdrDelay, TdrDdiDelay, TdrLimitCount, TdrLimitTime, TdrLevel, TdrDebugMode | Format-List
'== HKLM\SOFTWARE\QCOM\Drivers\DxKMD (значения, которые qcdx читает при StartDevice)'
Get-ChildItem -Recurse HKLM:\SOFTWARE\QCOM\Drivers\DxKMD -EA SilentlyContinue | ForEach-Object {
  $k = $_
  (Get-ItemProperty -LiteralPath $k.PSPath).PSObject.Properties | Where-Object { $_.Name -notlike 'PS*' } | ForEach-Object { "$($k.Name) $($_.Name)=$($_.Value)" }
}
'== end'
