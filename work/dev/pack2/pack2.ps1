param([Parameter(Mandatory=$true)][ValidateSet('status','preflight','baseline','add-nt-r7','add-nt-r8','add-nt-r9','add-nt-r10','add-gpu-a','add-gpu-d','rollback','collect','crash-on','crash-off')][string]$Action)
# pack2.ps1 v2 - upravlenie nablyudatelyami elishnt/elishgpu po shagam s proverkoj heshey.
# Zapusk na planshete (politika zapreschaet fayly):
#   powershell -NoProfile -ExecutionPolicy Bypass -Command "& ([scriptblock]::Create((Get-Content -Raw -Encoding UTF8 C:\elish\pack2\pack2.ps1))) -Action status"
# v2 (razbor komandy DeepSeek 2026-11-07): preflight DO ostanovki, vozvrat ustroystv pri sboe, bez ostavlennyh disabled,
# FileStream v try/finally, proverka reestra read-back, versionirovannye kopii, deystvie rollback.
$ErrorActionPreference = 'Continue'
$P = 'C:\elish\pack2'
$DRV = "$env:SystemRoot\System32\drivers"
$ts = Get-Date -Format 'yyyyMMdd-HHmmss'
$Known = @{
  'elishnt-r6.sys' = 'B60D07B52E77656CD86F1016635E6AA323F2EB86'
  'elishnt-r7.sys' = '83F407F4F754FDF926697050EAED12CF836F00E5'
  'elishnt-r8.sys' = '73F0818F5B94D3587B070AA77ECC497DA8F52916'
  'elishnt-r9.sys' = '6185E876B3BF964DE04185C358CDA8F90E21B656'
  'elishnt-r10.sys' = '451A03D32729F494735421F633065916CC140106'
  'elishgpu-a.sys' = '99FF169E1427836530964723C48A7F31A7CA7FA8'
  'elishgpu-d.sys' = '6A833A65D81A95AD152186112F021693D3F6DC6C'
}
$kNt  = 'HKLM:\SYSTEM\CurrentControlSet\Services\elishnt'
$kGpu = 'HKLM:\SYSTEM\CurrentControlSet\Services\elishgpu'
$devNt = 'ROOT\ELISHNT\0000'; $devGpu = 'ROOT\ELISHGPU\0000'
$script:Failed = $false

function Say($m) { Write-Host "[$(Get-Date -Format HH:mm:ss)] $m" }   # Write-Host: messages must NOT enter the return value of functions
function Fail($m) { $script:Failed = $true; Say "OSHIBKA: $m" }
function Sha($p) { if (Test-Path $p) { (Get-FileHash $p -Algorithm SHA1).Hash } else { 'absent' } }
function Label($h) { $m = $Known.GetEnumerator() | Where-Object { $_.Value -eq $h } | Select-Object -First 1; if ($m) { $m.Key } else { 'UNKNOWN' } }
function IsAdmin { ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator) }
function SvcState($n) { $s = Get-Service -Name $n -ErrorAction SilentlyContinue; if ($s) { [string]$s.Status } else { 'none' } }
function DevPresent($dev) { $o = (pnputil /enum-devices /instanceid $dev 2>&1) -join ' '; return ($o -match [regex]::Escape($dev)) }
function SetD($path, $name, $v) {
  if (-not (Test-Path $path)) { Fail "net klyucha reestra $path"; return $false }
  New-ItemProperty $path -Name $name -Value $v -PropertyType DWord -Force | Out-Null
  $r = (Get-ItemProperty $path -ErrorAction SilentlyContinue).$name
  if ($r -ne $v) { Fail "reestr $path\$name = $r (ozhidalos $v)"; return $false }
  return $true
}

# Preflight: vse proveryaetsya DO izmeneniy.
function Preflight($need) {
  $ok = $true
  if (-not (IsAdmin)) { Fail 'nuzhny prava administratora'; $ok = $false }
  foreach ($n in $need) {
    $f = "$P\$n"
    if (-not (Test-Path $f)) { Fail "net fayla $f"; $ok = $false; continue }
    $h = Sha $f
    if ($h -ne $Known[$n]) { Fail "hesh $n = $h, ozhidalsya $($Known[$n])"; $ok = $false }
  }
  foreach ($d in $devNt, $devGpu) { if (-not (DevPresent $d)) { Fail "ustroystvo $d ne naydeno"; $ok = $false } }
  foreach ($k in $kNt, $kGpu) { if (-not (Test-Path $k)) { Fail "net klyucha reestra $k"; $ok = $false } }
  $free = (Get-PSDrive C).Free; if ($free -lt 200MB) { Fail 'malo mesta na C:'; $ok = $false }
  if ($ok) { Say 'preflight OK' }
  return $ok
}

function SaveLogs() {
  $d = "C:\elish\logs\$ts"; New-Item -ItemType Directory -Force $d | Out-Null
  foreach ($l in 'elishnt.log','elishgpu.log','elishsleepst.log') { if (Test-Path "$env:SystemRoot\$l") { Copy-Item "$env:SystemRoot\$l" $d -Force } }
  Say "logi sohraneny v $d"; return $d
}

function StopDev($dev, $svc) {
  pnputil /disable-device $dev 2>&1 | Out-Null; Start-Sleep 2
  sc.exe stop $svc 2>&1 | Out-Null
  for ($i = 0; $i -lt 15; $i++) { $s = SvcState $svc; if ($s -in 'Stopped','none') { break }; Start-Sleep 1 }
  $s = SvcState $svc
  if ($s -notin 'Stopped','none') { Fail "sluzhba $svc ne ostanovilas ($s)"; return $false }
  Say "$svc ostanovlen ($s)"; return $true
}
# Vozvrat ustroystva v rabotu (ne ostavlyat disabled). $start=$true: restart-device.
function EnableDev($dev, $svc, $start) {
  pnputil /enable-device $dev 2>&1 | Out-Null; Start-Sleep 3
  if ($start) {
    pnputil /restart-device $dev 2>&1 | Out-Null
    for ($i = 0; $i -lt 20; $i++) { if ((SvcState $svc) -eq 'Running') { break }; Start-Sleep 1 }
  }
  Say "$svc : $(SvcState $svc)"
}

# Kopirovanie: hesh istochnika -> .new (write-through, FileStream v try/finally) -> sverka -> podmena; staryy fayl sohranyaetsya
# kak versionirovannaya kopiya dst.orig.<hesh>; pri lyubom sboe vosstanavlivaetsya staryy fayl.
function SafeCopy($src, $dst, $expect) {
  if ((Sha $src) -ne $expect) { Fail "hesh istochnika $src ne sovpal"; return $false }
  if ((Sha $dst) -eq $expect) { Say "uzhe stoit: $(Split-Path $dst -Leaf) ($(Label $expect))"; return $true }
  $tmp = "$dst.new"; $keep = $null
  try {
    $bytes = [IO.File]::ReadAllBytes($src)
    $fs = $null
    try { $fs = [IO.File]::Open($tmp, 'Create', 'Write', 'None'); $fs.Write($bytes, 0, $bytes.Length); $fs.Flush($true) } finally { if ($fs) { $fs.Dispose() } }
    if ((Sha $tmp) -ne $expect) { throw 'hesh vremennogo fayla ne sovpal' }
    if (Test-Path $dst) {
      $oldHash = Sha $dst
      $keep = "$dst.orig.$($oldHash.Substring(0,8))"
      if (-not (Test-Path $keep)) { Copy-Item $dst $keep -Force; if ((Sha $keep) -ne $oldHash) { throw 'rezervnaya kopiya povrezhdena' } }
      $aside = "$dst.old-$ts"
      Rename-Item $dst (Split-Path $aside -Leaf) -Force -ErrorAction Stop
      try { Move-Item $tmp $dst -Force -ErrorAction Stop } catch { Rename-Item $aside (Split-Path $dst -Leaf) -Force; throw "podmena ne udalas, staryy fayl vozvraschen: $_" }
      if ((Sha $dst) -ne $expect) { Remove-Item $dst -Force; Rename-Item $aside (Split-Path $dst -Leaf) -Force; throw 'hesh posle podmeny ne sovpal, staryy fayl vozvraschen' }
    } else {
      Move-Item $tmp $dst -Force -ErrorAction Stop
      if ((Sha $dst) -ne $expect) { throw 'hesh novogo fayla ne sovpal' }
    }
    Say "zapisan: $(Split-Path $dst -Leaf) = $(Sha $dst) ($(Label $expect))"; return $true
  } catch { Fail "SafeCopy: $_"; return $false }
  finally { if (Test-Path $tmp) { Remove-Item $tmp -Force -ErrorAction SilentlyContinue } }
}

# Odin shag: smenit drayver, pri sboe VSEGDA vernut ustroystvo v rabotu.
function Step($dev, $svc, $name, $srcName, $post) {
  $stopped = StopDev $dev $svc
  $ok = $false
  try {
    if ($stopped) { $ok = SafeCopy "$P\$srcName" "$DRV\$name.sys" $Known[$srcName] }
    if ($ok -and $post) { $ok = (& $post) }
  } finally {
    $start = $ok -and $script:StartAfter
    EnableDev $dev $svc $start
  }
  if (-not $ok) { Fail "shag $name ne vypolnen; ustroystvo vozvrascheno v rabotu (staryy drayver)" }
}
$script:StartAfter = $true

switch ($Action) {
'status' {
  Say "boot: $((Get-CimInstance Win32_OperatingSystem).LastBootUpTime)  now: $(Get-Date)  admin=$(IsAdmin)"
  foreach ($n in 'elishnt','elishgpu') { $h = Sha "$DRV\$n.sys"; Say "$n.sys $h ($(Label $h)) svc=$(SvcState $n) start=$((Get-ItemProperty "HKLM:\SYSTEM\CurrentControlSet\Services\$n" -ErrorAction SilentlyContinue).Start)" }
  Say ("elishgpu params: " + ((Get-ItemProperty $kGpu -ErrorAction SilentlyContinue | Select-Object Guard,StageB,StageC,StageD,OneShot,Snap | Out-String) -replace "\s+",' '))
  Say ("CrashControl: " + ((Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\CrashControl' | Select-Object AutoReboot,DisplayParameters,CrashDumpEnabled | Out-String) -replace "\s+",' '))
  Say 'sobytiya (Kernel-Power 41 / 6008 / 1001):'
  Get-WinEvent -FilterHashtable @{LogName='System';Id=41,6008,1001} -MaxEvents 6 -ErrorAction SilentlyContinue | ForEach-Object { '  ' + $_.TimeCreated.ToString('s') + ' id=' + $_.Id + ' ' + (($_.Message -replace "`r|`n",' ')).Substring(0,[Math]::Min(140,$_.Message.Length)) }
  foreach ($l in 'elishnt.log','elishgpu.log') { $f = "$env:SystemRoot\$l"; if (Test-Path $f) { $c = @(Get-Content $f); $last = if ($c.Count) { [string]$c[-1] } else { '' }; Say "$l : $((Get-Item $f).Length) bayt, strok $($c.Count), T= $(@($c | Where-Object { $_ -like 'T=*' }).Count), Q= $(@($c | Where-Object { $_ -like 'Q=*' }).Count)"; Say ("  poslednyaya: " + $last.Substring(0, [Math]::Min(160, $last.Length))) } else { Say "$l : net" } }
}
'preflight' { [void](Preflight @('elishnt-r6.sys','elishnt-r7.sys','elishgpu-a.sys','elishgpu-d.sys')) }
'baseline' {
  Say 'BAZA: elishnt r6, elishgpu fayl A bez zapuska (Start=4), StageB/C/D=0, OneShot=0, Snap=0'
  if (-not (Preflight @('elishnt-r6.sys','elishgpu-a.sys'))) { Say 'otmeneno: preflight ne proshel, nichego ne izmeneno'; break }
  SaveLogs | Out-Null
  $script:StartAfter = $false
  Step $devNt 'elishnt' 'elishnt' 'elishnt-r6.sys' $null
  Step $devGpu 'elishgpu' 'elishgpu' 'elishgpu-a.sys' $null
  if (-not $script:Failed) {
    foreach ($kv in @(@('Start',4),@('StageB',0),@('StageC',0),@('StageD',0),@('Guard',0),@('OneShot',0),@('Snap',0))) { [void](SetD $kGpu $kv[0] $kv[1]) }
    [void](SetD $kNt 'Start' 3)
    Remove-Item "$env:SystemRoot\elishnt.log","$env:SystemRoot\elishgpu.log" -ErrorAction SilentlyContinue
    Say 'ustroystva vklyucheny (ne perezapuskalis): primenitsya pri sleduyuschey zagruzke. Dalee: -Action status'
  }
}
'add-nt-r7' {
  Say 'SHAG: elishnt r7 (chtenie qcpep)'
  if (-not (Preflight @('elishnt-r7.sys'))) { Say 'otmeneno: nichego ne izmeneno'; break }
  SaveLogs | Out-Null
  Step $devNt 'elishnt' 'elishnt' 'elishnt-r7.sys' { if (SetD $kNt 'Start' 3) { Remove-Item "$env:SystemRoot\elishnt.log" -ErrorAction SilentlyContinue; $true } else { $false } }
}
'add-nt-r8' {
  Say 'SHAG: elishnt r8 (start ne zhdet reestr; chtenie qcpep)'
  if (-not (Preflight @('elishnt-r8.sys'))) { Say 'otmeneno: nichego ne izmeneno'; break }
  SaveLogs | Out-Null
  Step $devNt 'elishnt' 'elishnt' 'elishnt-r8.sys' { if (SetD $kNt 'Start' 3) { Remove-Item "$env:SystemRoot\elishnt.log" -ErrorAction SilentlyContinue; $true } else { $false } }
}
'add-nt-r9' {
  Say 'SHAG: elishnt r9 (qcpep: deskriptory ne razymenovyvayutsya, tolko klassifikatsiya ram/mmio)'
  if (-not (Preflight @('elishnt-r9.sys'))) { Say 'otmeneno: nichego ne izmeneno'; break }
  SaveLogs | Out-Null
  Step $devNt 'elishnt' 'elishnt' 'elishnt-r9.sys' { if (SetD $kNt 'Start' 3) { Remove-Item "$env:SystemRoot\elishnt.log" -ErrorAction SilentlyContinue; $true } else { $false } }
}
'add-nt-r10' {
  Say 'SHAG: elishnt r10 (qcpep: syrye zapisi kolca statistiki)'
  if (-not (Preflight @('elishnt-r10.sys'))) { Say 'otmeneno: nichego ne izmeneno'; break }
  SaveLogs | Out-Null
  Step $devNt 'elishnt' 'elishnt' 'elishnt-r10.sys' { if (SetD $kNt 'Start' 3) { Remove-Item "$env:SystemRoot\elishnt.log" -ErrorAction SilentlyContinue; $true } else { $false } }
}
'add-gpu-a' {
  Say 'SHAG: elishgpu A/B bez etapa D (odin snimok: Snap=1 na vremya zapuska)'
  if (-not (Preflight @('elishgpu-a.sys'))) { Say 'otmeneno: nichego ne izmeneno'; break }
  SaveLogs | Out-Null
  Step $devGpu 'elishgpu' 'elishgpu' 'elishgpu-a.sys' { $r = (SetD $kGpu 'Start' 3) -and (SetD $kGpu 'StageB' 1) -and (SetD $kGpu 'StageC' 0) -and (SetD $kGpu 'StageD' 0) -and (SetD $kGpu 'OneShot' 0) -and (SetD $kGpu 'Snap' 1); if ($r) { Remove-Item "$env:SystemRoot\elishgpu.log" -ErrorAction SilentlyContinue }; $r }
  if (-not $script:Failed) { Start-Sleep 5; [void](SetD $kGpu 'Snap' 0); Say 'Snap sbroshen v 0 posle zapuska' }
}
'add-gpu-d' {
  Say 'SHAG: elishgpu + etap D (display). TOLKO POD kd'
  if (-not (Preflight @('elishgpu-d.sys'))) { Say 'otmeneno: nichego ne izmeneno'; break }
  SaveLogs | Out-Null
  Step $devGpu 'elishgpu' 'elishgpu' 'elishgpu-d.sys' { $r = (SetD $kGpu 'Start' 3) -and (SetD $kGpu 'StageB' 1) -and (SetD $kGpu 'StageC' 0) -and (SetD $kGpu 'StageD' 1) -and (SetD $kGpu 'OneShot' 0) -and (SetD $kGpu 'Snap' 1); if ($r) { Remove-Item "$env:SystemRoot\elishgpu.log" -ErrorAction SilentlyContinue }; $r }
  if (-not $script:Failed) { Start-Sleep 5; [void](SetD $kGpu 'Snap' 0) }
}
'rollback' {
  Say 'ROLLBACK: vernut versionirovannye kopii *.orig.<hesh> (poslednie po vremeni)'
  foreach ($n in 'elishnt','elishgpu') {
    $o = Get-ChildItem "$DRV\$n.sys.orig.*" -ErrorAction SilentlyContinue | Sort-Object LastWriteTime -Descending | Select-Object -First 1
    if (-not $o) { Say "$n : net rezervnoy kopii"; continue }
    $dev = if ($n -eq 'elishnt') { $devNt } else { $devGpu }
    $h = $o.Name.Split('.')[-1]; $cur = Sha $o.FullName
    if (-not $cur.StartsWith($h, [StringComparison]::OrdinalIgnoreCase)) { Fail "$($o.Name): hesh kopii ne sovpadaet s imenem"; continue }
    [void](StopDev $dev $n)
    Copy-Item $o.FullName "$DRV\$n.sys" -Force
    Say "$n.sys := $($o.Name) ($(Sha "$DRV\$n.sys"))"
    EnableDev $dev $n $false
  }
}
'collect' {
  $d = SaveLogs
  Get-WinEvent -FilterHashtable @{LogName='System';Id=41,6008,1001,6005,6006} -MaxEvents 30 -ErrorAction SilentlyContinue | ForEach-Object { $_.TimeCreated.ToString('s') + ' id=' + $_.Id + ' ' + ($_.Message -replace "`r|`n",' ') } | Set-Content -Encoding UTF8 "$d\events.txt"
  powercfg /sleepstudy /output "$d\sleepstudy.html" /duration 1 2>&1 | Out-Null
  Say "sobrano v $d (logi, sobytiya, sleepstudy)"
}
'crash-on'  { $k = 'HKLM:\SYSTEM\CurrentControlSet\Control\CrashControl'; [void](SetD $k 'AutoReboot' 0); [void](SetD $k 'DisplayParameters' 1); Say 'BSOD ostaetsya na ekrane s parametrami' }
'crash-off' { $k = 'HKLM:\SYSTEM\CurrentControlSet\Control\CrashControl'; [void](SetD $k 'AutoReboot' 1); [void](SetD $k 'DisplayParameters' 0); Say 'BSOD perezagruzhaet avtomaticheski' }
}
if ($script:Failed) { Say 'ITOG: BYLI OSHIBKI (sm. vyshe)'; exit 2 } else { Say 'ITOG: OK' }
