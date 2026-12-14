# pack-install.ps1 - установка общего пакета драйверов НА ПЛАНШЕТЕ (запуск от администратора).
# По умолчанию DRY-RUN (только печатает действия). Реально - с -Apply.
# Политика запрещает запуск файлов, поэтому:
#   & ([scriptblock]::Create((Get-Content -Raw -Encoding UTF8 C:\elish\pkg\pack-install.ps1))) -Apply
# Что делает: проверка sha1 файлов пакета -> бэкап текущих -> безопасные дефолты реестра -> rename старого -> копия нового -> проверка sha1.
# Опасные функции ВЫКЛЮЧЕНЫ: ChgCtl=0, ChgTempCtl=0, ChgIclForce=0, ThermCtl=0, DspLife=0. Включать по одной, с перезагрузкой.
# Откат: pack-rollback.ps1 (читает C:\elish\pkg\backup\<метка>\state.json).
param([switch]$Apply, [string]$Pkg = 'C:\elish\pkg')
$ErrorActionPreference = 'Stop'
$ts = Get-Date -Format 'yyyyMMdd-HHmmss'
$S32 = "$env:SystemRoot\System32\drivers"
$bk = Join-Path $Pkg "backup\$ts"
$log = Join-Path $Pkg "install-$ts.log"
$state = @{ ts = $ts; files = @(); regs = @(); newservices = @() }
function L($m) { $s = "$(Get-Date -Format s) $m"; Write-Host $s; if ($Apply) { Add-Content -Path $log -Value $s -Encoding UTF8 } }
function Sha1($p) { (Get-FileHash -LiteralPath $p -Algorithm SHA1).Hash.ToLower() }
function SaveState { if ($Apply -and (Test-Path $bk)) { $state | ConvertTo-Json -Depth 6 | Set-Content -Path (Join-Path $bk 'state.json') -Encoding UTF8 } }
function Run($desc, [scriptblock]$sb) { if ($Apply) { L "DO  $desc"; & $sb } else { L "DRY $desc" } }

# --- пакет: файл => ожидаемый sha1 (подписанные, work\dev\signed на ПК)
$pack = [ordered]@{
  'elishbat-chgctl6.sys' = 'ff55a0a9aacf291fcdf11fbb048209f9507fc81c'
  'elishtsens-tc2.sys'   = '2cbf166cb92f3971dd8bd004b1e0ca561da53acb'
  'elishwav-p3c.sys'     = '00ad4bb9a297c980647bf8f506ff065777773913'
  'elishsleepst.sys'     = 'db87b1d13863428620f37dd63948ac619a00fab4'
  'nvtbb-disp.sys'       = '1c779ea86046169193e2ed43f8908b6657502df2'
  'elishpcie-gpio20.sys' = '8ae143f601a2ead632067d6336b8c81991b5bb0d'
}
# --- цели: что заменяем (elishsleepst - новая служба, отдельно ниже)
$targets = @(
  @{ src = 'elishbat-chgctl6.sys'; svc = 'elishbat';   dst = "$S32\elishbat.sys" },
  @{ src = 'elishtsens-tc2.sys';   svc = 'elishtsens'; dst = "$S32\elishtsens.sys" },
  @{ src = 'elishwav-p3c.sys';     svc = 'elishwav';   dst = $null },
  @{ src = 'nvtbb-disp.sys';       svc = 'nvtbb';      dst = "$S32\nvtbb.sys" },
  @{ src = 'elishpcie-gpio20.sys'; svc = 'elishpcie';  dst = "$S32\elishpcie.sys" }
)
# --- безопасные дефолты реестра
$svcR = 'HKLM:\SYSTEM\CurrentControlSet\Services'
$regs = @(
  @{ k = "$svcR\elishbat";   n = 'ChgCtl';      v = 0 },
  @{ k = "$svcR\elishbat";   n = 'ChgTempCtl';  v = 0 },
  @{ k = "$svcR\elishbat";   n = 'ChgIclForce'; v = 0 },
  @{ k = "$svcR\elishbat";   n = 'ChgEnOff';    v = 0 },
  @{ k = "$svcR\elishbat";   n = 'Guard';       v = 0 },
  @{ k = "$svcR\elishtsens"; n = 'ThermCtl';    v = 0 },
  @{ k = 'HKLM:\SYSTEM\CurrentControlSet\Enum\ACPI\ELSH3541\0\Device Parameters'; n = 'DspLife'; v = 0 }
)

L "pack-install start Apply=$Apply Pkg=$Pkg"
# 1) проверка файлов пакета
foreach ($f in $pack.Keys) {
  $p = Join-Path $Pkg $f
  if (-not (Test-Path -LiteralPath $p)) { throw "нет файла пакета: $p" }
  $h = Sha1 $p
  if ($h -ne $pack[$f]) { throw "sha1 не совпал: $f ($h != $($pack[$f]))" }
  $sig = (Get-AuthenticodeSignature -LiteralPath $p).Status
  L "ok  $f sha1=$h sig=$sig"
  if ($sig -eq 'NotSigned') { throw "не подписан: $f" }
}
if (-not (Test-Path (Join-Path $Pkg 'elishsleepst_system.cmd'))) { throw 'нет elishsleepst_system.cmd' }
if (Test-Path C:\elish\gpu\armed) { throw 'C:\elish\gpu\armed есть - GPU-прогон не завершён' }
$wav = @(Get-ChildItem "$env:SystemRoot\System32\DriverStore\FileRepository" -Directory -Filter 'elishwav.inf_*' -ErrorAction SilentlyContinue | ForEach-Object { Join-Path $_.FullName 'elishwav.sys' } | Where-Object { Test-Path $_ })
if ($wav.Count -ne 1) { throw "elishwav.sys в DriverStore: найдено $($wav.Count), ожидалась 1 копия" }
($targets | Where-Object { $_.svc -eq 'elishwav' }).dst = $wav[0]
$q = (& sc.exe query elishpcie) -join ' '
if ($q -notmatch 'STOPPED') { throw "elishpcie не STOPPED: $q" }
$t = Get-ScheduledTask -TaskName 'WiFiRetry' -ErrorAction SilentlyContinue
if ($t -and $t.State -eq 'Running') { throw 'задача WiFiRetry выполняется - повторить позже' }
foreach ($x in $targets) {
  if (-not (Test-Path -LiteralPath $x.dst)) { throw "целевого файла нет: $($x.dst)" }
  L "цель $($x.svc): $($x.dst) sha1=$(Sha1 $x.dst)"
}
# --- БЛОКЕРЫ: в DRY-RUN только печатаются, при -Apply установка отказывается
$blockers = @()
foreach ($svc in 'elishbat', 'elishtsens', 'elishwav') {
  if (-not (Test-Path "$svcR\$svc")) { $blockers += "нет ключа службы $svc" }
}
$wImg = (Get-ItemProperty "$svcR\elishwav" -ErrorAction SilentlyContinue).ImagePath
L "elishwav ImagePath=$wImg (замена идёт в DriverStore: $($wav[0]))"
$enumK = 'SYSTEM\CurrentControlSet\Enum\ACPI\ELSH3541\0\Device Parameters'
$enumOk = $false
try { $h = [Microsoft.Win32.Registry]::LocalMachine.OpenSubKey($enumK, $true); if ($h) { $enumOk = $true; $h.Close() } } catch { }
if (-not $enumOk) { $blockers += "ключ Enum\ACPI\ELSH3541\0\Device Parameters отсутствует или недоступен на запись администратору: DspLife не выставить, а у p3c умолчание DspLife=1 (опасная функция)" }
if (Test-Path (Join-Path $Pkg 'backup')) {
  $prev = @(Get-ChildItem (Join-Path $Pkg 'backup') -Directory -ErrorAction SilentlyContinue | Where-Object { Test-Path (Join-Path $_.FullName 'state.json') })
  if ($prev.Count -gt 0) { $blockers += "уже есть установка ($($prev[-1].Name)): сначала pack-rollback.ps1 и очистить backup, иначе откат потеряет исходное состояние" }
}
foreach ($b in $blockers) { L "БЛОКЕР: $b" }
if ($Apply -and $blockers.Count -gt 0) { throw "установка отменена: $($blockers.Count) блокер(ов)" }

# 2) бэкап текущих файлов
Run "mkdir $bk" { New-Item -ItemType Directory -Force $bk | Out-Null }
foreach ($x in $targets) {
  $n = [IO.Path]::GetFileName($x.dst)
  $xdst = $x.dst; $bkf = Join-Path $bk $n
  Run "backup $xdst -> $bkf" { Copy-Item -LiteralPath $xdst -Destination $bkf -Force }
  $state.files += @{ svc = $x.svc; dst = $x.dst; bak = $bkf; oldsha1 = (Sha1 $x.dst); newsha1 = $pack[$x.src]; renamed = "$($x.dst).pre-pack-$ts" }
}
# 3) реестр: сохранить старые значения, записать безопасные (state.json пишется после КАЖДОГО значения)
foreach ($r in $regs) {
  if (-not (Test-Path -LiteralPath $r.k)) {
    if ($r.k -like '*Enum*') { L "ПРОПУСК $($r.k) (ключа нет)"; continue }
  }
  $has = $false; $old = $null
  if (Test-Path -LiteralPath $r.k) {
    $pr = Get-ItemProperty -LiteralPath $r.k -ErrorAction SilentlyContinue
    if ($pr -and ($pr.PSObject.Properties.Name -contains $r.n)) { $has = $true; $old = $pr.($r.n) }
  }
  $state.regs += @{ k = $r.k; n = $r.n; had = $has; old = $old }
  $oldtxt = if ($has) { $old } else { '<нет>' }
  L "reg $($r.k)\$($r.n): было $oldtxt -> $($r.v)"
  $rk = $r.k; $rn = $r.n; $rv = $r.v
  SaveState
  Run "set $rn" { New-ItemProperty -LiteralPath $rk -Name $rn -Value $rv -PropertyType DWord -Force | Out-Null }
}
SaveState   # откат возможен с этого момента (rollback пропускает то, что ещё не переименовано)
# 4) замена файлов: grant на папку, rename старого, копия нового, проверка
foreach ($x in $targets) {
  $dst = $x.dst; $dir = Split-Path $dst -Parent; $pre = "$dst.pre-pack-$ts"; $src = Join-Path $Pkg $x.src; $want = $pack[$x.src]
  # права на папку выдаём ТОЛЬКО если простой rename не прошёл (не трогаем владельца общей System32\drivers зря)
  Run "rename $dst -> $pre (при отказе: takeown+icacls на папку и повтор)" {
    try { Rename-Item -LiteralPath $dst -NewName ([IO.Path]::GetFileName($pre)) -ErrorAction Stop }
    catch {
      L "rename отказан ($_), выдаю права на $dir"
      & takeown.exe /f $dir /a | Out-Null; & icacls.exe $dir /grant '*S-1-5-32-544:(OI)(CI)F' | Out-Null
      Rename-Item -LiteralPath $dst -NewName ([IO.Path]::GetFileName($pre)) -ErrorAction Stop
    }
  }
  Run "copy $src -> $dst" { Copy-Item -LiteralPath $src -Destination $dst -Force }
  if ($Apply) {
    $h = Sha1 $dst
    if ($h -ne $want) { throw "после копии sha1 не совпал: $dst $h (откат: pack-rollback.ps1)" }
    L "ok  $dst = $h"
  }
}
# 5) elishsleepst - НОВАЯ служба (по work\dev\aoss-stats\INSTALL.md)
$ss = "$S32\elishsleepst.sys"
if (-not (Test-Path $ss) -and -not (Test-Path "$svcR\elishsleepst")) {
  $state.newservices += 'elishsleepst'; SaveState   # до установки: при сбое откат всё равно уберёт службу
  Run 'install elishsleepst (copy + service + ROOT-устройство через SYSTEM-задачу)' {
    Copy-Item -LiteralPath (Join-Path $Pkg 'elishsleepst.sys') -Destination $ss -Force
    if ((Sha1 $ss) -ne $pack['elishsleepst.sys']) { throw 'elishsleepst sha1' }
    $k = "$svcR\elishsleepst"
    New-Item -Path $k -Force | Out-Null
    New-ItemProperty $k -Name Type -Value 1 -PropertyType DWord -Force | Out-Null
    New-ItemProperty $k -Name Start -Value 3 -PropertyType DWord -Force | Out-Null
    New-ItemProperty $k -Name ErrorControl -Value 1 -PropertyType DWord -Force | Out-Null
    New-ItemProperty $k -Name ImagePath -Value '\SystemRoot\System32\drivers\elishsleepst.sys' -PropertyType ExpandString -Force | Out-Null
    New-ItemProperty $k -Name DisplayName -Value 'elish AOSS/RPMh sleep stats (read-only)' -PropertyType String -Force | Out-Null
    New-ItemProperty $k -Name Guard -Value 0 -PropertyType DWord -Force | Out-Null
    New-ItemProperty $k -Name OneShot -Value 1 -PropertyType DWord -Force | Out-Null
    $cmd = "$env:SystemRoot\Temp\elishsleepst_system.cmd"; $done = "$env:SystemRoot\Temp\elishsleepst_system.done"
    Remove-Item $done -ErrorAction SilentlyContinue
    Copy-Item -LiteralPath (Join-Path $Pkg 'elishsleepst_system.cmd') -Destination $cmd -Force
    $null = cmd /c "schtasks /create /tn elishsleepst_setup /ru SYSTEM /sc once /st 23:59 /tr ""\""$cmd\"" install"" /f 2>&1"
    $null = cmd /c "schtasks /run /tn elishsleepst_setup 2>&1"
    $t0 = Get-Date
    while (-not (Test-Path $done) -and ((Get-Date) - $t0).TotalSeconds -lt 30) { Start-Sleep -Milliseconds 500 }
    $null = cmd /c "schtasks /delete /tn elishsleepst_setup /f 2>&1"
    if (-not (Test-Path $done)) { throw 'elishsleepst_system.done не появился' }
    L ('done: ' + ((Get-Content $done) -join ' | '))
  }
} else { L 'elishsleepst уже установлен - пропуск (проверь версию вручную)' }

# 6) сброс на диск + состояние для отката
if ($Apply) {
  foreach ($k in ($regs | ForEach-Object { $_.k } | Sort-Object -Unique)) {
    try { $rk = [Microsoft.Win32.Registry]::LocalMachine.OpenSubKey($k.Substring(6)); if ($rk) { $rk.Flush(); $rk.Close() } } catch { L "flush ${k}: $_" }
  }
  Write-VolumeCache -DriveLetter C -ErrorAction SilentlyContinue
  SaveState
  L "ГОТОВО. Состояние для отката: $bk\state.json. Дальше: ПЕРЕЗАГРУЗКА целиком (не restart-device), первая загрузка под kd."
} else { L 'DRY-RUN завершён, ничего не изменено. Для установки добавь -Apply.' }
