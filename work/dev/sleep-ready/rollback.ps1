#requires -Version 5.1
<#
.SYNOPSIS
  Откат изменений sleep-ready по state.json (power/tasks/bt).

.DESCRIPTION
  Читает C:\elish\pkg\backup-sleepready\<метка>\state.json, который пишут
  power-sleep-on.ps1, tasks-sleep-friendly.ps1 и bt-d3-test.ps1, и возвращает
  старые значения в обратном порядке.

  Поддерживаемые изменения:
    power   — AC/DC текущей схемы (powercfg /setacvalueindex, /setdcvalueindex)
    reg     — DoNotEnterD3 в service/device-копиях QcBluetooth
    task    — Enabled задачи \elish-gpu-wd (только если её отключали)
    service — StartType/состояние elishlink (только если отключали)

  По умолчанию DRY-RUN: только печатает, что вернёт. Реально — с -Apply.
  Без -Stamp берётся самая свежая метка с state.json.

.PARAMETER Apply
  Выполнить откат. Без параметра — DRY-RUN.

.PARAMETER Pkg
  Каталог backup-sleepready. По умолчанию C:\elish\pkg.

.PARAMETER Stamp
  Конкретная метка (имя папки в backup-sleepready). Без неё — последняя.

.PARAMETER StateFile
  Полный путь к state.json (переопределяет -Stamp).

.EXAMPLE
  & ([scriptblock]::Create((Get-Content -Raw -Encoding UTF8 C:\elish\pkg\sleep-ready\rollback.ps1)))

.EXAMPLE
  & ([scriptblock]::Create((Get-Content -Raw -Encoding UTF8 C:\elish\pkg\sleep-ready\rollback.ps1))) -Apply

.EXAMPLE
  & ([scriptblock]::Create((Get-Content -Raw -Encoding UTF8 C:\elish\pkg\sleep-ready\rollback.ps1))) -Apply -Stamp 20261106-153000

.NOTES
  Планшет elish, Windows 11 ARM64, Windows PowerShell 5.1, администратор.
  После отката настроек питания/службы/задачи — перезагрузка (для BT обязательна).
  Файл сохранён в UTF-8 с BOM.
#>
[CmdletBinding()]
param(
    [switch]$Apply,
    [string]$Pkg = 'C:\elish\pkg',
    [string]$Stamp = '',
    [string]$StateFile = ''
)

$ErrorActionPreference = 'Stop'
$tool = 'rollback'
$ts = Get-Date -Format 'yyyyMMdd-HHmmss'
$bkRoot = Join-Path $Pkg 'backup-sleepready'
$script:LogPath = $null
$script:Utf8Bom = New-Object System.Text.UTF8Encoding($true)

function Test-Admin {
    $id = [Security.Principal.WindowsIdentity]::GetCurrent()
    $p = New-Object Security.Principal.WindowsPrincipal($id)
    return $p.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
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
    } catch { }
}

function Normalize-StartType([string]$Value) {
    switch ($Value) {
        'Auto' { return 'Automatic' }
        'Automatic' { return 'Automatic' }
        'Manual' { return 'Manual' }
        'Disabled' { return 'Disabled' }
        default { return $Value }
    }
}

function Get-ActiveScheme {
    $raw = (& powercfg.exe /getactivescheme 2>&1 | Out-String)
    $m = [regex]::Match($raw, '[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}')
    if ($m.Success) { return $m.Value }
    return ''
}

function Get-PowerValueRaw([string]$Scheme, [string]$Sub, [string]$Setting) {
    $raw = (& powercfg.exe /query $Scheme $Sub $Setting 2>&1 | Out-String)
    if ($LASTEXITCODE -ne 0) { throw "powercfg /query $Scheme $Sub ${Setting}: $raw" }
    $m = [regex]::Matches($raw, '0x([0-9a-fA-F]+)')
    if ($m.Count -lt 2) { throw "не удалось разобрать AC/DC: $raw" }
    return [pscustomobject]@{
        Ac = [Convert]::ToInt64($m[$m.Count - 2].Groups[1].Value, 16)
        Dc = [Convert]::ToInt64($m[$m.Count - 1].Groups[1].Value, 16)
    }
}

function Restore-RegValue($Change) {
    $path = [string]$Change.path
    $name = [string]$Change.name
    if (-not (Test-Path -LiteralPath $path)) {
        if ($Change.hadValue) { throw "ключ $path отсутствует — некуда вернуть $name" }
        L "already no key: $path"
        return
    }
    if ($Change.hadValue) {
        $kind = [string]$Change.oldKind
        if (-not $kind) { $kind = 'DWord' }
        $old = $Change.oldValue
        if ($null -eq $old) {
            switch ($kind) {
                'String' { $old = '' }
                'ExpandString' { $old = '' }
                'MultiString' { $old = @() }
                'Binary' { $old = [byte[]]@() }
                default { $old = 0 }
            }
        }
        New-ItemProperty -LiteralPath $path -Name $name -Value $old -PropertyType $kind -Force -ErrorAction Stop | Out-Null
        $k = Get-Item -LiteralPath $path -ErrorAction Stop
        $now = $k.GetValue($name, $null, [Microsoft.Win32.RegistryValueOptions]::DoNotExpandEnvironmentNames)
        $k.Close()
        if ([string]$now -ne [string]$old) { throw "read-back $path\$name = '$now', ожидалось '$old'" }
        L "OK  reg $path\$name = $now"
    } else {
        Remove-ItemProperty -LiteralPath $path -Name $name -ErrorAction SilentlyContinue
        $k = Get-Item -LiteralPath $path -ErrorAction Stop
        $names = @($k.GetValueNames())
        $subs = @($k.GetSubKeyNames())
        $k.Close()
        if ($names -contains $name) { throw "read-back: $path\$name всё ещё существует" }
        if ($Change.keyCreated -and $names.Count -eq 0 -and $subs.Count -eq 0) {
            Remove-Item -LiteralPath $path -Force -ErrorAction SilentlyContinue
            L "OK  reg $path\$name удалён; созданный пустой ключ удалён"
        } else {
            L "OK  reg $path\$name удалён"
        }
    }
}

if ($StateFile) {
    if (-not (Test-Path -LiteralPath $StateFile)) { throw "нет state.json: $StateFile" }
    $sf = (Resolve-Path -LiteralPath $StateFile).Path
    $bk = Split-Path -Parent $sf
} elseif ($Stamp) {
    $bk = Join-Path $bkRoot $Stamp
    $sf = Join-Path $bk 'state.json'
    if (-not (Test-Path -LiteralPath $sf)) { throw "нет state.json: $sf" }
} else {
    if (-not (Test-Path -LiteralPath $bkRoot)) { throw "нет каталога $bkRoot" }
    $dirs = @(Get-ChildItem -LiteralPath $bkRoot -Directory -ErrorAction SilentlyContinue | Where-Object { Test-Path -LiteralPath (Join-Path $_.FullName 'state.json') } | Sort-Object Name)
    if ($dirs.Count -eq 0) { throw "в $bkRoot нет ни одной метки с state.json" }
    $bk = $dirs[$dirs.Count - 1].FullName
    $sf = Join-Path $bk 'state.json'
}

$st = Get-Content -Raw -Encoding UTF8 -LiteralPath $sf | ConvertFrom-Json
if ($null -eq $st.changes) { throw "в $sf нет поля changes" }
$changes = @($st.changes)
if ($changes.Count -eq 0) {
    Write-Host "В $sf нет изменений — откатывать нечего."
    exit 0
}

$script:LogPath = Join-Path $bk ("rollback-{0}.log" -f $ts)
try {
    [IO.File]::WriteAllText($script:LogPath, "# $tool $ts Apply=$Apply state=$sf`r`n", $script:Utf8Bom)
} catch {
    $script:LogPath = $null
}

L "start $tool Apply=$Apply state=$sf tool=$($st.tool) ts=$($st.ts) changes=$($changes.Count)"
if (-not (Test-Path -LiteralPath $bk)) { throw "нет папки $bk" }
if ($Apply -and -not (Test-Admin)) { throw 'для отката нужен запуск от администратора' }

$fails = @()
$powerSchemes = @{}
$regPaths = @{}

for ($i = $changes.Count - 1; $i -ge 0; $i--) {
    $c = $changes[$i]
    $kind = [string]$c.kind
    L "--- [$($i + 1)/$($changes.Count)] kind=$kind"
    try {
        switch ($kind) {
            'power' {
                $scheme = [string]$c.scheme
                $sub = [string]$c.sub
                $setting = [string]$c.setting
                $alias = [string]$c.alias
                $ac = [int64]$c.acBefore
                $dc = [int64]$c.dcBefore
                L ("DO restore power {0}: AC={1} DC={2} (scheme {3})" -f $alias, $ac, $dc, $scheme)
                if ($Apply) {
                    $o1 = (& powercfg.exe /setacvalueindex $scheme $sub $setting $ac 2>&1 | Out-String)
                    if ($LASTEXITCODE -ne 0) { throw "powercfg /setacvalueindex $alias=$ac`: $o1" }
                    $o2 = (& powercfg.exe /setdcvalueindex $scheme $sub $setting $dc 2>&1 | Out-String)
                    if ($LASTEXITCODE -ne 0) { throw "powercfg /setdcvalueindex $alias=$dc`: $o2" }
                    $now = Get-PowerValueRaw $scheme $sub $setting
                    if (([int64]$now.Ac -ne $ac) -or ([int64]$now.Dc -ne $dc)) {
                        throw "read-back ${alias}: AC=$($now.Ac) DC=$($now.Dc), ожидалось AC=$ac DC=$dc"
                    }
                    L "OK  power $alias = AC=$($now.Ac) DC=$($now.Dc)"
                    $powerSchemes[$scheme] = $true
                }
            }
            'reg' {
                $p = [string]$c.path
                $n = [string]$c.name
                if ($c.hadValue) {
                    L ("DO restore reg {0}\{1} = {2} ({3})" -f $p, $n, $c.oldValue, $c.oldKind)
                } else {
                    L ("DO remove reg {0}\{1}" -f $p, $n)
                }
                if ($Apply) {
                    Restore-RegValue $c
                    $regPaths[$p] = $true
                }
            }
            'task' {
                $tp = [string]$c.taskPath
                $tn = [string]$c.taskName
                $want = [bool]$c.wasEnabled
                L "DO restore task $tp$tn enabled=$want"
                if ($Apply) {
                    $t = Get-ScheduledTask -TaskPath $tp -TaskName $tn -ErrorAction Stop
                    if ($want) {
                        if ([string]$t.State -eq 'Disabled') { Enable-ScheduledTask -TaskPath $tp -TaskName $tn -ErrorAction Stop | Out-Null }
                    } else {
                        if ([string]$t.State -ne 'Disabled') { Disable-ScheduledTask -TaskPath $tp -TaskName $tn -ErrorAction Stop | Out-Null }
                    }
                    $t2 = Get-ScheduledTask -TaskPath $tp -TaskName $tn -ErrorAction Stop
                    $ok = if ($want) { [string]$t2.State -ne 'Disabled' } else { [string]$t2.State -eq 'Disabled' }
                    if (-not $ok) { throw "read-back task $tp$tn state=$($t2.State), ожидалось enabled=$want" }
                    L "OK  task $tp$tn state=$($t2.State)"
                }
            }
            'service' {
                $name = [string]$c.name
                $start = Normalize-StartType ([string]$c.startBefore)
                $stateBefore = [string]$c.stateBefore
                L "DO restore service $name start=$start state=$stateBefore"
                if ($Apply) {
                    $svc = Get-Service -Name $name -ErrorAction Stop
                    Set-Service -Name $name -StartupType $start -ErrorAction Stop
                    if ($stateBefore -eq 'Running' -and $svc.Status -ne 'Running') { Start-Service -Name $name -ErrorAction Stop }
                    if ($stateBefore -eq 'Stopped' -and $svc.Status -eq 'Running') { Stop-Service -Name $name -Force -ErrorAction Stop }
                    $svc2 = Get-Service -Name $name -ErrorAction Stop
                    $nowStart = [string]$svc2.StartType
                    if ($nowStart -eq 'Auto') { $nowStart = 'Automatic' }
                    if ($nowStart -ne $start) { throw "read-back service $name start=$nowStart, ожидалось $start" }
                    if ($stateBefore -in @('Running', 'Stopped') -and [string]$svc2.Status -ne $stateBefore) {
                        throw "read-back service $name state=$($svc2.Status), ожидалось $stateBefore"
                    }
                    L "OK  service $name start=$nowStart state=$($svc2.Status)"
                }
            }
            default {
                throw "неизвестный kind='$kind' в $sf"
            }
        }
    } catch {
        $fails += "[$($i + 1)/$($changes.Count)] ${kind}: $_"
        L "ОШИБКА [$($i + 1)/$($changes.Count)] ${kind}: $_"
    }
}

if ($Apply) {
    # Активируем исходную схему, только если она всё ещё активна (не меняем выбор пользователя).
    if ($powerSchemes.Count -gt 0) {
        $active = Get-ActiveScheme
        foreach ($scheme in $powerSchemes.Keys) {
            if ($active -eq $scheme) {
                $o = (& powercfg.exe /setactive $scheme 2>&1 | Out-String)
                if ($LASTEXITCODE -ne 0) { L "WARN powercfg /setactive $scheme`: $o" } else { L "powercfg /setactive $scheme OK" }
            } else {
                L "WARN схема $scheme не активна (активна $active); значения восстановлены в ней, но применит их активация схемы"
            }
        }
    }
    foreach ($p in $regPaths.Keys) { Flush-RegKey $p }
    Flush-RegKey 'HKLM:\SYSTEM\CurrentControlSet\Control\Power'
    Write-Cache
}

if ($fails.Count -gt 0) {
    L "ОТКАТ С ОШИБКАМИ ($($fails.Count)):"
    foreach ($f in $fails) { L "  $f" }
    L 'Проверьте state.json и повторите; для BT/питания после успешного отката нужна перезагрузка.'
    exit 1
}

if ($Apply) {
    L 'Откат выполнен. Перезагрузите планшет целиком (особенно если менялся DoNotEnterD3 или elishlink).'
} else {
    L 'DRY-RUN отката завершён, ничего не изменено. Для выполнения добавьте -Apply.'
}
exit 0
