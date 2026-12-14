# pack-rollback.ps1 - откат пакета НА ПЛАНШЕТЕ по state.json. Без -Apply - DRY-RUN.
#   & ([scriptblock]::Create((Get-Content -Raw -Encoding UTF8 C:\elish\pkg\pack-rollback.ps1))) -Apply [-Stamp 20261106-101500]
# Без -Stamp берётся самая свежая папка backup. После отката - ПЕРЕЗАГРУЗКА.
param([switch]$Apply, [string]$Pkg = 'C:\elish\pkg', [string]$Stamp = '')
$ErrorActionPreference = 'Stop'
function L($m) { Write-Host "$(Get-Date -Format s) $m" }
function Sha1($p) { (Get-FileHash -LiteralPath $p -Algorithm SHA1).Hash.ToLower() }
function Run($desc, [scriptblock]$sb) { if ($Apply) { L "DO  $desc"; & $sb } else { L "DRY $desc" } }
$bkRoot = Join-Path $Pkg 'backup'
if (-not $Stamp) { $Stamp = (Get-ChildItem $bkRoot -Directory | Where-Object { Test-Path (Join-Path $_.FullName 'state.json') } | Sort-Object Name | Select-Object -Last 1).Name }
if (-not $Stamp) { throw 'нет backup с state.json' }
$bk = Join-Path $bkRoot $Stamp
$st = Get-Content -Raw -Encoding UTF8 (Join-Path $bk 'state.json') | ConvertFrom-Json
L "rollback из $bk Apply=$Apply"

# 1) файлы: вернуть из бэкапа, проверить sha1 старого
$fails = @()
$granted = @{}
foreach ($f in @($st.files)) {
  try {
    if (-not (Test-Path -LiteralPath $f.bak)) { throw "нет бэкапа $($f.bak)" }
    if ((Sha1 $f.bak) -ne $f.oldsha1) { throw "бэкап повреждён: $($f.bak)" }
    $dst = $f.dst; $bak = $f.bak; $dir = Split-Path $dst -Parent
    if ((Test-Path -LiteralPath $dst) -and ((Sha1 $dst) -eq $f.oldsha1)) { L "уже старый: $dst"; continue }
    if (Test-Path -LiteralPath $dst) {
      $tmp = "$dst.rolled-$Stamp"
      Run "rename нового $dst -> $tmp (при отказе: права на папку и повтор)" {
        try { Rename-Item -LiteralPath $dst -NewName ([IO.Path]::GetFileName($tmp)) -ErrorAction Stop }
        catch {
          L "rename отказан ($_), выдаю права на $dir"
          & takeown.exe /f $dir /a | Out-Null; & icacls.exe $dir /grant '*S-1-5-32-544:(OI)(CI)F' | Out-Null
          Rename-Item -LiteralPath $dst -NewName ([IO.Path]::GetFileName($tmp)) -ErrorAction Stop
        }
      }
    }
    Run "copy $bak -> $dst" { Copy-Item -LiteralPath $bak -Destination $dst -Force }
    if ($Apply) { if ((Sha1 $dst) -ne $f.oldsha1) { throw "после отката sha1 не совпал: $dst" }; L "ok  $dst = старый $($f.oldsha1)" }
  } catch { $fails += "$($f.dst): $_"; L "ОШИБКА $($f.dst): $_" }
}
# 2) реестр: восстановить прежние значения / удалить созданные
foreach ($r in @($st.regs)) {
  $rk = $r.k; $rn = $r.n
  if ($r.had) { $ov = $r.old; Run "restore $rk\$rn = $ov" { New-ItemProperty -LiteralPath $rk -Name $rn -Value $ov -PropertyType DWord -Force | Out-Null } }
  else { Run "remove $rk\$rn" { Remove-ItemProperty -LiteralPath $rk -Name $rn -ErrorAction SilentlyContinue } }
}
# 3) новые службы (elishsleepst): снять устройство и службу, удалить файл
foreach ($s in @($st.newservices)) {
  if ($s -eq 'elishsleepst') {
    Run 'uninstall elishsleepst' {
      $cmd = "$env:SystemRoot\Temp\elishsleepst_system.cmd"; $done = "$env:SystemRoot\Temp\elishsleepst_system.done"
      if (-not (Test-Path $cmd) -and (Test-Path (Join-Path $Pkg 'elishsleepst_system.cmd'))) { Copy-Item (Join-Path $Pkg 'elishsleepst_system.cmd') $cmd -Force }
      if (Test-Path $cmd) {
        Remove-Item $done -ErrorAction SilentlyContinue
        $null = cmd /c "schtasks /create /tn elishsleepst_setup /ru SYSTEM /sc once /st 23:59 /tr ""\""$cmd\"" uninstall"" /f 2>&1"
        $null = cmd /c "schtasks /run /tn elishsleepst_setup 2>&1"
        $t0 = Get-Date; while (-not (Test-Path $done) -and ((Get-Date) - $t0).TotalSeconds -lt 30) { Start-Sleep -Milliseconds 500 }
        $null = cmd /c "schtasks /delete /tn elishsleepst_setup /f 2>&1"
        if (-not (Test-Path $done)) { L 'ВНИМАНИЕ: elishsleepst_system.done не появился - узел ROOT\ELISHSLEEPST мог остаться' } else { L ('uninstall: ' + ((Get-Content $done) -join ' | ')) }
      } else { L 'ВНИМАНИЕ: elishsleepst_system.cmd не найден - узел ROOT\ELISHSLEEPST не снят' }
      Remove-Item -Recurse -Force 'HKLM:\SYSTEM\CurrentControlSet\Services\elishsleepst' -ErrorAction SilentlyContinue
      Rename-Item "$env:SystemRoot\System32\drivers\elishsleepst.sys" "elishsleepst.sys.rolled-$Stamp" -ErrorAction SilentlyContinue
    }
  }
}
if ($Apply) {
  foreach ($k in (@($st.regs) | ForEach-Object { $_.k } | Sort-Object -Unique)) {
    try { $h = [Microsoft.Win32.Registry]::LocalMachine.OpenSubKey($k.Substring(6)); if ($h) { $h.Flush(); $h.Close() } } catch { L "flush ${k}: $_" }
  }
  Write-VolumeCache -DriveLetter C -ErrorAction SilentlyContinue
  if ($fails.Count -gt 0) { L "ОТКАТ С ОШИБКАМИ ($($fails.Count)):"; $fails | ForEach-Object { L "  $_" } }
  L 'Откат выполнен. Перезагрузить планшет целиком. Если батарея NotPresent: Guard=0 и перезагрузка.'
} else { L 'DRY-RUN откат завершён, ничего не изменено.' }
