#requires -Version 5.1
<#
.SYNOPSIS
  Переключатель QcBluetooth Parameters\DoNotEnterD3 (0/1) в service- и device-копии.

.DESCRIPTION
  audit-leftovers, п.6: DoNotEnterD3=1 не даёт BT-чипу уходить в D3 и является
  голосом против DRIPS. Для одного теста сна нужно уметь поставить 0 и так же
  обратимо вернуть 1.

  Скрипт пишет DWORD DoNotEnterD3 в две копии:
    service: HKLM\SYSTEM\CurrentControlSet\Services\QcBluetooth\Parameters
    device:  HKLM\SYSTEM\CurrentControlSet\Enum\ACPI\QCOM2571\<instance>\Parameters
             (INF qcbtfmuart8250.inf: [QCABTUART.NT] AddReg=BTUART.AddReg,
              [BTUART.AddReg] HKR, Parameters, ... — HKR это ключ устройства)

  Если на планшете есть старая/совместимая копия
  <instance>\Device Parameters\Parameters (или значение прямо в Device Parameters),
  и в ней уже есть DoNotEnterD3, она тоже обновляется — чтобы не оставить
  расхождение. Новых «лишних» копий не создаётся: если <instance>\Parameters
  отсутствует, создаётся именно она (как в INF).

  По умолчанию DRY-RUN. Изменения — только с -Apply. Старые значения пишутся
  в C:\elish\pkg\backup-sleepready\<метка>\state.json; откат — rollback.ps1.

  Устройства НЕ перезапускаются: pnputil/restart-device, Restart-Service,
  Disable/Enable-PnpDevice не вызываются. Для применения нужна перезагрузка
  Windows — скрипт печатает эту подсказку.

.PARAMETER Value
  0 или 1. По умолчанию 0 (тестовый режим: разрешить D3).

.PARAMETER Apply
  Применить. Без этого параметра — DRY-RUN.

.PARAMETER Pkg
  Каталог для backup-sleepready и логов. По умолчанию C:\elish\pkg.

.EXAMPLE
  # Посмотреть текущие значения и что будет изменено
  & ([scriptblock]::Create((Get-Content -Raw -Encoding UTF8 C:\elish\pkg\sleep-ready\bt-d3-test.ps1))) -Value 0

.EXAMPLE
  # Поставить 0 в обе копии
  & ([scriptblock]::Create((Get-Content -Raw -Encoding UTF8 C:\elish\pkg\sleep-ready\bt-d3-test.ps1))) -Value 0 -Apply

.EXAMPLE
  # Вернуть 1
  & ([scriptblock]::Create((Get-Content -Raw -Encoding UTF8 C:\elish\pkg\sleep-ready\bt-d3-test.ps1))) -Value 1 -Apply

.NOTES
  Планшет elish, Windows 11 ARM64, Windows PowerShell 5.1, администратор.
  Файл сохранён в UTF-8 с BOM.
#>
[CmdletBinding()]
param(
    [ValidateSet(0, 1)]
    [int]$Value = 0,
    [switch]$Apply,
    [string]$Pkg = 'C:\elish\pkg'
)

$ErrorActionPreference = 'Stop'
$tool = 'bt-d3-test'
$ts = Get-Date -Format 'yyyyMMdd-HHmmss'
$bkRoot = Join-Path $Pkg 'backup-sleepready'
$bk = Join-Path $bkRoot $ts
$statePath = Join-Path $bk 'state.json'
$script:LogPath = $null
$script:State = $null
$script:Changed = 0

function Test-Admin {
    $id = [Security.Principal.WindowsIdentity]::GetCurrent()
    $p = New-Object Security.Principal.WindowsPrincipal($id)
    return $p.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}

function Start-Log {
    if (-not (Test-Path -LiteralPath $Pkg)) {
        if (-not $Apply) { return }
        New-Item -ItemType Directory -Force -Path $Pkg | Out-Null
    }
    $script:LogPath = Join-Path $Pkg ("{0}-{1}.log" -f $tool, $ts)
    try {
        $enc = New-Object System.Text.UTF8Encoding($true)
        [IO.File]::WriteAllText($script:LogPath, "# $tool $ts Apply=$Apply Value=$Value`r`n", $enc)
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
    if (-not $Apply -or ($null -eq $script:State)) { return }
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
    } catch { }
}

function Get-BtDeviceInstancePaths {
    # Основной путь: ACPI\QCOM2571 (INF qcbtfmuart8250.inf: ACPI\VEN_QCOM&DEV_2571).
    # Если не нашли — WMI-фильтр по Service=QcBluetooth.
    $paths = New-Object System.Collections.ArrayList
    $acpi = 'HKLM:\SYSTEM\CurrentControlSet\Enum\ACPI'
    if (Test-Path -LiteralPath $acpi) {
        $devs = @(Get-ChildItem -LiteralPath $acpi -ErrorAction SilentlyContinue | Where-Object { $_.PSChildName -like 'QCOM2571*' })
        foreach ($dev in $devs) {
            foreach ($inst in @(Get-ChildItem -LiteralPath $dev.PSPath -ErrorAction SilentlyContinue)) {
                $props = Get-ItemProperty -LiteralPath $inst.PSPath -ErrorAction SilentlyContinue
                $svc = $null
                if ($props -and ($props.PSObject.Properties.Name -contains 'Service')) { $svc = [string]$props.Service }
                if ($svc -eq 'QcBluetooth' -or $svc -eq 'qcbtfmuart') {
                    $p = $inst.Name -replace '^HKEY_LOCAL_MACHINE', 'HKLM:'
                    [void]$paths.Add($p)
                }
            }
        }
    }
    if ($paths.Count -eq 0) {
        $pnp = @(Get-CimInstance Win32_PnPEntity -Filter "Service='QcBluetooth'" -ErrorAction SilentlyContinue)
        foreach ($d in $pnp) {
            if ($d.DeviceID) {
                [void]$paths.Add('HKLM:\SYSTEM\CurrentControlSet\Enum\' + [string]$d.DeviceID)
            }
        }
    }
    return @($paths | Select-Object -Unique)
}

function Add-Target($List, [string]$Role, [string]$Path, [string]$Note) {
    foreach ($x in @($List)) {
        if ($x.Path -ieq $Path) { return }
    }
    [void]$List.Add([pscustomobject]@{ Role = $Role; Path = $Path; Note = $Note })
}

$isAdmin = Test-Admin
if (-not $isAdmin) {
    if ($Apply) { throw 'нужен запуск от администратора: запись в HKLM и состояние службы QcBluetooth' }
}

if ($Apply -and (Test-Path -LiteralPath $bk)) {
    throw "метка $ts уже существует: $bk. Подождите секунду и повторите (или укажите другой -Pkg)."
}

Start-Log
L "start $tool Apply=$Apply Value=$Value Pkg=$Pkg"
if (-not $isAdmin) { L 'WARN: процесс не администратор; DRY-RUN может быть неполным' }

try {
    $targets = New-Object System.Collections.ArrayList

    # 1) service-копия
    $svcKey = 'HKLM:\SYSTEM\CurrentControlSet\Services\QcBluetooth'
    $svcParams = Join-Path $svcKey 'Parameters'
    $svc = Get-Service -Name 'QcBluetooth' -ErrorAction SilentlyContinue
    if (-not (Test-Path -LiteralPath $svcKey)) {
        L 'WARN service: ключ HKLM\SYSTEM\CurrentControlSet\Services\QcBluetooth не найден'
    } elseif (-not (Test-Path -LiteralPath $svcParams)) {
        L "service: ключ Parameters отсутствует — при -Apply он будет создан ($svcParams)"
        Add-Target $targets 'service' $svcParams 'создать Parameters (в INF есть device-копия)'
    } else {
        Add-Target $targets 'service' $svcParams 'service-копия'
    }
    if ($svc) { L "service QcBluetooth: state=$($svc.Status) start=$($svc.StartType)" } else { L 'WARN service QcBluetooth: служба не найдена' }

    # 2) device-копии
    $devices = @(Get-BtDeviceInstancePaths)
    L "device instances: $($devices.Count)"
    foreach ($dp in $devices) {
        L "  device: $dp"
        $params = Join-Path $dp 'Parameters'
        if (Test-Path -LiteralPath $params) {
            Add-Target $targets 'device' $params 'device Parameters (INF HKR)'
        } else {
            Add-Target $targets 'device' $params 'создать device Parameters (INF HKR)'
        }

        # Совместимая старая копия: Device Parameters\Parameters, только если там уже есть значение.
        $dpKey = Join-Path $dp 'Device Parameters'
        if (Test-Path -LiteralPath $dpKey) {
            $dpParams = Join-Path $dpKey 'Parameters'
            if (Test-Path -LiteralPath $dpParams) {
                $k = Get-Item -LiteralPath $dpParams -ErrorAction SilentlyContinue
                if ($k -and (@($k.GetValueNames()) -contains 'DoNotEnterD3')) {
                    Add-Target $targets 'device-driver' $dpParams 'совместимая Device Parameters\Parameters (значение уже есть)'
                }
            }
            $k2 = Get-Item -LiteralPath $dpKey -ErrorAction SilentlyContinue
            if ($k2 -and (@($k2.GetValueNames()) -contains 'DoNotEnterD3')) {
                Add-Target $targets 'device-driver' $dpKey 'значение прямо в Device Parameters'
            }
        }
    }
    if ($devices.Count -eq 0) {
        L 'WARN device: активный экземпляр ACPI\QCOM2571 с Service=QcBluetooth не найден; будет изменена только service-копия'
    }

    if ($targets.Count -eq 0) { throw 'не найдено ни одной копии Parameters для QcBluetooth' }

    # 3) чтение/запись каждой копии
    $rows = @()
    foreach ($t in $targets) {
        $exists = Test-Path -LiteralPath $t.Path
        $had = $false
        $old = $null
        $oldKind = $null
        if ($exists) {
            $k = Get-Item -LiteralPath $t.Path -ErrorAction Stop
            if (@($k.GetValueNames()) -contains 'DoNotEnterD3') {
                $had = $true
                $old = $k.GetValue('DoNotEnterD3', $null, [Microsoft.Win32.RegistryValueOptions]::DoNotExpandEnvironmentNames)
                $oldKind = [string]$k.GetValueKind('DoNotEnterD3')
            }
            $k.Close()
        }
        $oldText = if ($had) { "$old ($oldKind)" } else { '<нет>' }
        L ("target {0}: {1} [{2}] exists={3} DoNotEnterD3={4} -> {5}" -f $t.Role, $t.Path, $t.Note, $exists, $oldText, $Value)

        if ($had -and ([int64]$old -eq [int64]$Value)) {
            L "already $($t.Role): DoNotEnterD3=$Value"
            $rows += [pscustomobject]@{ Role = $t.Role; Path = $t.Path; Had = $had; Old = $old; New = $Value; ReadBack = $old; Status = 'already' }
            continue
        }

        if ($null -eq $script:State) {
            $script:State = [ordered]@{
                tool = $tool
                version = 1
                ts = $ts
                apply = [bool]$Apply
                computer = $env:COMPUTERNAME
                changes = @()
            }
        }
        $change = [ordered]@{
            kind = 'reg'
            role = $t.Role
            path = $t.Path
            name = 'DoNotEnterD3'
            hadKey = $exists
            hadValue = $had
            oldValue = $old
            oldKind = $oldKind
            newValue = [int]$Value
            keyCreated = $false
            readBack = $null
        }
        $script:State.changes += $change
        Save-State

        if (-not $Apply) {
            L "DRY would set $($t.Path)\DoNotEnterD3 = $Value"
            $rows += [pscustomobject]@{ Role = $t.Role; Path = $t.Path; Had = $had; Old = $old; New = $Value; ReadBack = $null; Status = 'dry' }
            continue
        }

        if (-not $exists) {
            New-Item -Path $t.Path -Force -ErrorAction Stop | Out-Null
            $change.keyCreated = $true
        }
        New-ItemProperty -LiteralPath $t.Path -Name 'DoNotEnterD3' -Value ([int]$Value) -PropertyType DWord -Force -ErrorAction Stop | Out-Null
        $k2 = Get-Item -LiteralPath $t.Path -ErrorAction Stop
        if (-not (@($k2.GetValueNames()) -contains 'DoNotEnterD3')) {
            $k2.Close()
            throw "read-back: значение DoNotEnterD3 не появилось в $($t.Path)"
        }
        $after = $k2.GetValue('DoNotEnterD3', $null, [Microsoft.Win32.RegistryValueOptions]::DoNotExpandEnvironmentNames)
        $afterKind = [string]$k2.GetValueKind('DoNotEnterD3')
        $k2.Close()
        $change.readBack = $after
        Save-State
        if (([int64]$after -ne [int64]$Value) -or ($afterKind -ne 'DWord')) {
            throw "read-back $($t.Path): DoNotEnterD3=$after ($afterKind), ожидалось $Value (DWord)"
        }
        $script:Changed++
        L "OK  $($t.Role): $($t.Path)\DoNotEnterD3 = $after ($afterKind)"
        $rows += [pscustomobject]@{ Role = $t.Role; Path = $t.Path; Had = $had; Old = $old; New = $Value; ReadBack = $after; Status = 'ok' }
    }

    $rows | Format-Table -AutoSize -Wrap | Out-String | Write-Host

    # 4) flush только тронутых ключей
    if ($Apply -and $script:Changed -gt 0) {
        foreach ($t in $targets) { Flush-RegKey $t.Path }
        Flush-RegKey $svcKey
        Write-Cache
        L "state: $statePath"
    }

    L 'ПОДСКАЗКА: устройства/служба QcBluetooth НЕ перезапускались. Для применения значения нужна ПЕРЕЗАГРУЗКА Windows.'
    L 'Откат: rollback.ps1 -Apply (без -Stamp — последняя метка; или -Stamp <метка>).'
    L 'Не запускайте pnputil /restart-device и Restart-Service в этом тесте: скрипт этого не делал.'

    if ($Apply -and $script:Changed -eq 0) { L 'Изменений нет: все копии уже имели нужное значение.' }
    exit 0
} catch {
    L "ERROR: $_"
    exit 1
} finally {
    Flush-Log
}
