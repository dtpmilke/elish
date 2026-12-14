#requires -Version 5.1
<#
.SYNOPSIS
  Готовит текущую схему питания elish к тестам сна (НЕ включает сон прямо сейчас).

.DESCRIPTION
  Меняет только пять настроек текущей схемы питания:
    VIDEOIDLE     AC=120 c, DC=60 c   (экран гаснет через 2 мин / 1 мин)
    STANDBYIDLE   AC=300 c, DC=300 c (сон через 5 мин)
    HIBERNATEIDLE AC=0,   DC=0       (автогибернации нет)
    HYBRIDSLEEP   AC=0,   DC=0       (гибридный сон выключен)
    RTCWAKE       AC=0,   DC=0       (таймеры пробуждения не будят систему)

  По умолчанию скрипт работает в DRY-RUN: читает и печатает, что бы изменил.
  Реальные изменения — только с -Apply. Перед каждым изменением старые значения
  пишутся в C:\elish\pkg\backup-sleepready\<метка>\state.json; откат — rollback.ps1.

  ВАЖНО (стойкость через перезагрузку):
    audit-leftovers, п.4: значения STANDBYIDLE/VIDEOIDLE/HIBERNATEIDLE=0 ставят
    install-watchdog.ps1:9-10 (разово) и служба elishlink (elishlink.c:628-630,
    при каждом старте службы). install-watchdog не является задачей автозапуска,
    а elishlink — является. Если служба elishlink установлена и не Disabled,
    скрипт после -Apply завершится с кодом 2 и предупреждением: настройки
    переживут перезагрузку только после -DisableElishlink (или ручного
    отключения службы). Отключение службы — отдельная обратимая правка:
    она сохраняется в state.json и возвращается rollback.ps1.

  ВАЖНО (риск экрана):
    elishlink.c:627 прямо пишет: без драйверов пробуждения Modern Standby
    не возвращает экран, поэтому экран не гасили. VIDEOIDLE>0 может оставить
    планшет с погасшим экраном. Первый прогон — при живом SSH и заряженной
    батарее; кнопка питания должна быть доступна.

.PARAMETER Apply
  Применить изменения. Без этого параметра — только DRY-RUN.

.PARAMETER Pkg
  Каталог для backup-sleepready и логов. По умолчанию C:\elish\pkg.

.PARAMETER DisableElishlink
  Разрешить отключить службу elishlink (Start=Disabled, служба остановлена),
  чтобы она не вернула timeout=0 при следующей загрузке. Это изменение
  сохраняется в state.json и откатывается rollback.ps1. Без флага служба
  не трогается, а скрипт честно сообщает, что стойкости через перезагрузку нет.

.EXAMPLE
  # Только посмотреть, ничего не менять
  & ([scriptblock]::Create((Get-Content -Raw -Encoding UTF8 C:\elish\pkg\sleep-ready\power-sleep-on.ps1)))

.EXAMPLE
  # Применить настройки питания и отключить известный источник сброса
  & ([scriptblock]::Create((Get-Content -Raw -Encoding UTF8 C:\elish\pkg\sleep-ready\power-sleep-on.ps1))) -Apply -DisableElishlink

.NOTES
  Планшет elish, Windows 11 ARM64, Windows PowerShell 5.1, администратор.
  Скрипт НЕ запускает сон, НЕ трогает BCD, драйверы и qcpep.
  Файл сохранён в UTF-8 с BOM.
#>
[CmdletBinding()]
param(
    [switch]$Apply,
    [string]$Pkg = 'C:\elish\pkg',
    [switch]$DisableElishlink
)

$ErrorActionPreference = 'Stop'
$tool = 'power-sleep-on'
$ts = Get-Date -Format 'yyyyMMdd-HHmmss'
$bkRoot = Join-Path $Pkg 'backup-sleepready'
$bk = Join-Path $bkRoot $ts
$statePath = Join-Path $bk 'state.json'
$script:LogPath = $null
$script:State = $null

# GUID-ы схемы/подгрупп/настроек. Алиасы powercfg локализованы, GUID-ы — нет.
$SUB_SLEEP = '238c9fa8-0aad-41ed-83f4-97be242c8f20'
$SUB_VIDEO = '7516b95f-f776-4464-8c53-06167f40cc99'
$SET_STANDBY = '29f6c1db-86da-48c5-9fdb-f2b67b1f44da'
$SET_HYBRID = '94ac6d29-73ce-41a6-809f-6363ba21b47e'
$SET_HIBERNATE = '9d7815a6-7ee4-497e-8888-515a05f02364'
$SET_RTCWAKE = 'bd3b718a-0680-4d9d-8ab2-e1d2b4ac806d'
$SET_VIDEO = '3c0bc021-c8a8-4e07-a973-6b14cbcb2b7e'

$settings = @(
    [pscustomobject]@{ Alias = 'VIDEOIDLE';     Sub = $SUB_VIDEO; SubAlias = 'SUB_VIDEO'; Setting = $SET_VIDEO;     Ac = 120; Dc = 60;  Unit = 'сек'; Comment = 'экран гаснет: 2 мин AC / 1 мин DC' },
    [pscustomobject]@{ Alias = 'STANDBYIDLE';   Sub = $SUB_SLEEP; SubAlias = 'SUB_SLEEP'; Setting = $SET_STANDBY;   Ac = 300; Dc = 300; Unit = 'сек'; Comment = 'сон через 5 мин AC/DC' },
    [pscustomobject]@{ Alias = 'HIBERNATEIDLE'; Sub = $SUB_SLEEP; SubAlias = 'SUB_SLEEP'; Setting = $SET_HIBERNATE; Ac = 0;   Dc = 0;   Unit = 'сек'; Comment = 'автогибернация принудительно 0' },
    [pscustomobject]@{ Alias = 'HYBRIDSLEEP';   Sub = $SUB_SLEEP; SubAlias = 'SUB_SLEEP'; Setting = $SET_HYBRID;    Ac = 0;   Dc = 0;   Unit = '0/1'; Comment = 'гибридный спящий режим выключен' },
    [pscustomobject]@{ Alias = 'RTCWAKE';       Sub = $SUB_SLEEP; SubAlias = 'SUB_SLEEP'; Setting = $SET_RTCWAKE;   Ac = 0;   Dc = 0;   Unit = '0/1/2'; Comment = 'таймеры пробуждения отключены' }
)

function Test-Admin {
    $id = [Security.Principal.WindowsIdentity]::GetCurrent()
    $p = New-Object Security.Principal.WindowsPrincipal($id)
    return $p.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

function Start-Log {
    # В -Apply лог лежит рядом со state.json; в DRY-RUN — в Pkg, если он существует.
    $dir = if ($Apply) { $bk } else { $Pkg }
    if (-not (Test-Path -LiteralPath $dir)) {
        if (-not $Apply) { return }
        New-Item -ItemType Directory -Force -Path $dir | Out-Null
    }
    $script:LogPath = Join-Path $dir ("{0}-{1}.log" -f $tool, $ts)
    try {
        $enc = New-Object System.Text.UTF8Encoding($true)
        [IO.File]::WriteAllText($script:LogPath, "# $tool $ts Apply=$Apply`r`n", $enc)
    } catch {
        $script:LogPath = $null
    }
}

function L([string]$Message) {
    $line = "{0} {1}" -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $Message
    Write-Host $line
    if ($script:LogPath) {
        try {
            $enc = New-Object System.Text.UTF8Encoding($false)
            [IO.File]::AppendAllText($script:LogPath, $line + "`r`n", $enc)
        } catch { }
    }
}

function Flush-Log {
    if ($script:LogPath -and (Test-Path -LiteralPath $script:LogPath)) {
        try {
            $fs = [IO.File]::Open($script:LogPath, [IO.FileMode]::Open, [IO.FileAccess]::ReadWrite, [IO.FileShare]::Read)
            $fs.Flush($true)
            $fs.Close()
        } catch { }
    }
}

function Save-State {
    if (-not $Apply) { return }
    if (-not (Test-Path -LiteralPath $bk)) { New-Item -ItemType Directory -Force -Path $bk | Out-Null }
    $script:State | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $statePath -Encoding UTF8
}

function Flush-RegKey([string]$Path) {
    if ($Path -notmatch '^HKLM:\\') { return }
    $sub = $Path.Substring(6)
    try {
        $k = [Microsoft.Win32.Registry]::LocalMachine.OpenSubKey($sub, $true)
        if ($k) { $k.Flush(); $k.Close() }
    } catch {
        L "WARN flush ${Path}: $_"
    }
}

function Write-Cache {
    try {
        if (Get-Command -Name Write-VolumeCache -ErrorAction SilentlyContinue) {
            Write-VolumeCache -DriveLetter C -ErrorAction Stop
        }
    } catch {
        L "WARN Write-VolumeCache: $_"
    }
}

function Get-ServiceStartMode([string]$Name) {
    $w = Get-CimInstance Win32_Service -Filter "Name='$Name'" -ErrorAction SilentlyContinue
    if ($w) {
        switch ([string]$w.StartMode) {
            'Auto' { return 'Automatic' }
            'Automatic' { return 'Automatic' }
            'Manual' { return 'Manual' }
            'Disabled' { return 'Disabled' }
            default { return [string]$w.StartMode }
        }
    }
    $s = Get-Service -Name $Name -ErrorAction SilentlyContinue
    if ($s) { return [string]$s.StartType }
    return $null
}

function Get-PowerValue([string]$Sub, [string]$Setting, [string]$Alias) {
    $raw = (& powercfg.exe /query $script:Scheme $Sub $Setting 2>&1 | Out-String)
    if ($LASTEXITCODE -ne 0) { throw "powercfg /query $Alias завершился с кодом $LASTEXITCODE`: $raw" }
    $m = [regex]::Matches($raw, '0x([0-9a-fA-F]+)')
    if ($m.Count -lt 2) { throw "не удалось разобрать AC/DC для $Alias; вывод: $raw" }
    $ac = [Convert]::ToInt64($m[$m.Count - 2].Groups[1].Value, 16)
    $dc = [Convert]::ToInt64($m[$m.Count - 1].Groups[1].Value, 16)
    return [pscustomobject]@{ Ac = $ac; Dc = $dc; Raw = $raw }
}

function Set-PowerValue([string]$Sub, [string]$Setting, [string]$Alias, [int64]$Ac, [int64]$Dc) {
    $o1 = (& powercfg.exe /setacvalueindex $script:Scheme $Sub $Setting $Ac 2>&1 | Out-String)
    if ($LASTEXITCODE -ne 0) { throw "powercfg /setacvalueindex ${Alias}=${Ac}: $o1" }
    $o2 = (& powercfg.exe /setdcvalueindex $script:Scheme $Sub $Setting $Dc 2>&1 | Out-String)
    if ($LASTEXITCODE -ne 0) { throw "powercfg /setdcvalueindex ${Alias}=${Dc}: $o2" }
}

$isAdmin = Test-Admin
if (-not $isAdmin) {
    if ($Apply) { throw 'нужен запуск от администратора: powercfg меняет системную схему питания' }
}

if ($Apply -and (Test-Path -LiteralPath $bk)) {
    throw "метка $ts уже существует: $bk. Подождите секунду и повторите (или укажите другой -Pkg)."
}
if ($Apply) { New-Item -ItemType Directory -Force -Path $bk | Out-Null }
Start-Log

L "start $tool Apply=$Apply Pkg=$Pkg DisableElishlink=$DisableElishlink"
if (-not $isAdmin) { L 'WARN: процесс не администратор; DRY-RUN может быть неполным' }
L 'WARN: VIDEOIDLE=120/60 гасит экран; elishlink.c:627 предупреждает, что Modern Standby без драйверов пробуждения может не вернуть экран. Первый прогон — при SSH и заряженной батарее.'

try {
    $actRaw = (& powercfg.exe /getactivescheme 2>&1 | Out-String)
    if ($LASTEXITCODE -ne 0) { throw "powercfg /getactivescheme: $actRaw" }
    $m = [regex]::Match($actRaw, '[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}')
    if (-not $m.Success) { throw "не удалось найти GUID активной схемы: $actRaw" }
    $scheme = $m.Value
    $schemeName = ''
    $nm = [regex]::Match($actRaw, '\(([^)]+)\)')
    if ($nm.Success) { $schemeName = $nm.Groups[1].Value }
    $script:Scheme = $scheme
    L "active scheme: $scheme ($schemeName)"

    $script:State = [ordered]@{
        tool = $tool
        version = 1
        ts = $ts
        apply = [bool]$Apply
        computer = $env:COMPUTERNAME
        user = "$env:USERDOMAIN\$env:USERNAME"
        scheme = $scheme
        schemeName = $schemeName
        schemeWasActive = $true
        changes = @()
    }

    # 1) Прочитать все старые значения ДО любых изменений.
    $before = @{}
    foreach ($s in $settings) {
        $v = Get-PowerValue $s.Sub $s.Setting $s.Alias
        $before[$s.Alias] = $v
        L ("before {0}: AC={1} DC={2} ({3})" -f $s.Alias, $v.Ac, $v.Dc, $s.Unit)
    }

    # 2) Найти известные источники сброса и политики, которые переопределят значения.
    $resetSources = @()
    $svc = Get-Service -Name 'elishlink' -ErrorAction SilentlyContinue
    $svcStart = $null
    $svcState = $null
    if ($svc) {
        $svcStart = Get-ServiceStartMode 'elishlink'
        $svcState = [string]$svc.Status
        L "elishlink: state=$svcState start=$svcStart"
        if (@('Automatic', 'Boot', 'System') -contains $svcStart) {
            $resetSources += "служба elishlink (start=$svcStart) при каждом старте выполняет powercfg /change ... 0 (elishlink.c:628-630)"
        } elseif ($svcStart -ne 'Disabled') {
            L "WARN elishlink start=${svcStart}: при загрузке не стартует, но ручной/внешний старт сбросит timeout=0 (elishlink.c:628-630)"
        }
    } else {
        L 'elishlink: служба не установлена'
    }

    foreach ($s in $settings) {
        $pol = "HKLM:\SOFTWARE\Policies\Microsoft\Power\PowerSettings\$($s.Sub)\$($s.Setting)"
        if (Test-Path -LiteralPath $pol) {
            $pr = Get-ItemProperty -LiteralPath $pol -ErrorAction SilentlyContinue
            $names = @($pr.PSObject.Properties.Name)
            if (($names -contains 'ACSettingIndex') -or ($names -contains 'DCSettingIndex')) {
                $resetSources += "политика $pol (AC=$($pr.ACSettingIndex), DC=$($pr.DCSettingIndex)) переопределяет схему"
            }
        }
    }

    $iw = 'C:\elish\gpu\install-watchdog.ps1'
    if (Test-Path -LiteralPath $iw) {
        L "INFO: $iw существует (разовый установщик; ставит timeout=0, но не является задачей автозапуска)"
    }
    $hb = Get-ItemProperty -LiteralPath 'HKLM:\SYSTEM\CurrentControlSet\Control\Session Manager\Power' -Name HiberbootEnabled -ErrorAction SilentlyContinue
    if ($hb) { L "INFO: HiberbootEnabled=$($hb.HiberbootEnabled) (fast startup; на sleepstudy влияет косвенно)" }

    if ($resetSources.Count -gt 0) {
        foreach ($r in $resetSources) { L "WARN reset-source: $r" }
    } else {
        L 'reset-source: активных известных источников сброса не найдено'
    }

    # 3) Опционально отключить elishlink — иначе её старт вернёт 0 после перезагрузки.
    if ($DisableElishlink) {
        if (-not $svc) {
            L 'DisableElishlink: служба elishlink не установлена — нечего отключать'
        } elseif ($svcStart -eq 'Disabled') {
            L 'DisableElishlink: служба elishlink уже Disabled'
        } else {
            $change = [ordered]@{
                kind = 'service'
                name = 'elishlink'
                startBefore = $svcStart
                stateBefore = $svcState
                startAfter = 'Disabled'
                stateAfter = $null
                changed = $false
            }
            $script:State.changes += $change
            Save-State
            L "DO disable elishlink: start $svcStart -> Disabled; state $svcState -> Stopped"
            if ($Apply) {
                if ($svc.Status -eq 'Running') { Stop-Service -Name 'elishlink' -Force -ErrorAction Stop }
                Set-Service -Name 'elishlink' -StartupType Disabled -ErrorAction Stop
                $svc2 = Get-Service -Name 'elishlink' -ErrorAction Stop
                $start2 = Get-ServiceStartMode 'elishlink'
                if (($start2 -ne 'Disabled') -or ($svc2.Status -eq 'Running')) {
                    throw "elishlink read-back не сошёлся: start=$start2 state=$($svc2.Status)"
                }
                $change.startAfter = $start2
                $change.stateAfter = [string]$svc2.Status
                $change.changed = $true
                Save-State
                L "OK  elishlink: start=$start2 state=$($svc2.Status)"
            } else {
                L 'DRY would disable elishlink (изменение не сделано)'
            }
        }
    }

    # 4) Применить настройки по одной, с сохранением старого значения и read-back.
    foreach ($s in $settings) {
        $b = $before[$s.Alias]
        if (([int64]$b.Ac -eq [int64]$s.Ac) -and ([int64]$b.Dc -eq [int64]$s.Dc)) {
            L "already $($s.Alias): AC=$($b.Ac) DC=$($b.Dc)"
            continue
        }
        $change = [ordered]@{
            kind = 'power'
            scheme = $scheme
            sub = $s.Sub
            subAlias = $s.SubAlias
            setting = $s.Setting
            alias = $s.Alias
            unit = $s.Unit
            acBefore = [int64]$b.Ac
            dcBefore = [int64]$b.Dc
            acAfter = [int64]$s.Ac
            dcAfter = [int64]$s.Dc
            acReadBack = $null
            dcReadBack = $null
        }
        $script:State.changes += $change
        Save-State
        L ("DO {0}: AC {1} -> {2}, DC {3} -> {4} ({5})" -f $s.Alias, $b.Ac, $s.Ac, $b.Dc, $s.Dc, $s.Comment)
        if (-not $Apply) {
            L ("DRY would set {0}: AC={1} DC={2}" -f $s.Alias, $s.Ac, $s.Dc)
            continue
        }
        Set-PowerValue $s.Sub $s.Setting $s.Alias ([int64]$s.Ac) ([int64]$s.Dc)
        $a = Get-PowerValue $s.Sub $s.Setting $s.Alias
        $change.acReadBack = [int64]$a.Ac
        $change.dcReadBack = [int64]$a.Dc
        Save-State
        if (([int64]$a.Ac -ne [int64]$s.Ac) -or ([int64]$a.Dc -ne [int64]$s.Dc)) {
            throw "read-back $($s.Alias) не сошёлся: AC=$($a.Ac) DC=$($a.Dc), ожидалось AC=$($s.Ac) DC=$($s.Dc)"
        }
        L "OK  $($s.Alias): AC=$($a.Ac) DC=$($a.Dc)"
    }

    if ($Apply) {
        $act = (& powercfg.exe /setactive $scheme 2>&1 | Out-String)
        if ($LASTEXITCODE -ne 0) { throw "powercfg /setactive $scheme`: $act" }
        L "powercfg /setactive $scheme OK"

        # Финальный read-back всех значений, включая те, что уже совпадали.
        $bad = @()
        $rows = @()
        foreach ($s in $settings) {
            $a = Get-PowerValue $s.Sub $s.Setting $s.Alias
            $rows += [pscustomobject]@{
                Setting = $s.Alias
                AC = [int64]$a.Ac
                DC = [int64]$a.Dc
                Unit = $s.Unit
                Expected = ("AC={0} DC={1}" -f $s.Ac, $s.Dc)
            }
            if (([int64]$a.Ac -ne [int64]$s.Ac) -or ([int64]$a.Dc -ne [int64]$s.Dc)) {
                $bad += "$($s.Alias): AC=$($a.Ac) DC=$($a.Dc) (ожидалось AC=$($s.Ac) DC=$($s.Dc))"
            }
        }
        $rows | Format-Table -AutoSize | Out-String | Write-Host
        if ($bad.Count -gt 0) { throw ("итоговый read-back не сошёлся:`r`n  " + ($bad -join "`r`n  ")) }

        # Стойкость через перезагрузку: elishlink должен быть Disabled, политик быть не должно.
        $persistProblems = @()
        $svcNow = Get-Service -Name 'elishlink' -ErrorAction SilentlyContinue
        if ($svcNow) {
            $startNow = Get-ServiceStartMode 'elishlink'
            if (@('Automatic', 'Boot', 'System') -contains $startNow) {
                $persistProblems += "elishlink start=$startNow — при следующем старте службы вернёт timeout=0 (elishlink.c:628-630); используйте -DisableElishlink"
            } elseif ($startNow -ne 'Disabled') {
                L "WARN persist: elishlink start=$startNow — при загрузке не стартует, но ручной/внешний старт сбросит timeout=0"
            }
        }
        foreach ($s in $settings) {
            $pol = "HKLM:\SOFTWARE\Policies\Microsoft\Power\PowerSettings\$($s.Sub)\$($s.Setting)"
            if (Test-Path -LiteralPath $pol) {
                $pr = Get-ItemProperty -LiteralPath $pol -ErrorAction SilentlyContinue
                $names = @($pr.PSObject.Properties.Name)
                if (($names -contains 'ACSettingIndex') -or ($names -contains 'DCSettingIndex')) {
                    $persistProblems += "политика $pol переопределяет $($s.Alias)"
                }
            }
        }
        if ($persistProblems.Count -gt 0) {
            foreach ($p in $persistProblems) { L "WARN persist: $p" }
            L 'ИТОГ: значения применены, но НЕ переживут перезагрузку без устранения источников выше.'
        } else {
            L 'ИТОГ: значения применены и известных источников сброса нет.'
        }

        Flush-RegKey 'HKLM:\SYSTEM\CurrentControlSet\Control\Power'
        Flush-RegKey "HKLM:\SYSTEM\CurrentControlSet\Control\Power\User\PowerSchemes\$scheme"
        Write-Cache
        L "state: $statePath"
    } else {
        $rows = @()
        foreach ($s in $settings) {
            $b = $before[$s.Alias]
            $rows += [pscustomobject]@{
                Setting = $s.Alias
                BeforeAC = [int64]$b.Ac
                BeforeDC = [int64]$b.Dc
                AfterAC = [int64]$s.Ac
                AfterDC = [int64]$s.Dc
                Unit = $s.Unit
            }
        }
        $rows | Format-Table -AutoSize | Out-String | Write-Host
        L 'DRY-RUN завершён, ничего не изменено. Для применения добавьте -Apply.'
        if ($resetSources.Count -gt 0) {
            L 'DRY-RUN: после -Apply потребуется устранить reset-source, иначе значения не переживут перезагрузку.'
        }
    }

    if ($Apply) {
        if ($persistProblems.Count -gt 0) { exit 2 } else { exit 0 }
    }
    exit 0
} catch {
    L "ERROR: $_"
    exit 1
} finally {
    Flush-Log
}
