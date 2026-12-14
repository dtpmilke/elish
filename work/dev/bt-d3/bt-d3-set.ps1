#requires -Version 5.1
<#
.SYNOPSIS
  Записывает DoNotEnterD3 (и, по желанию, RadioRtD2Enabled) ТОЛЬКО в ключ
  драйвера qcbtfmuart8250:
  HKLM\SYSTEM\CurrentControlSet\Control\Class\{e0cbf06c-...}\<NNNN>\Parameters

.DESCRIPTION
  <NNNN> берётся из значения Driver экземпляра
  HKLM\SYSTEM\CurrentControlSet\Enum\ACPI\QCOM2571\<inst>.
  Именно этот ключ драйвер открывает через
  WdfDeviceOpenRegistryKey(..., PLUGPLAY_REGKEY_DRIVER=2, ...) + "Parameters"
  (декомпиляция qcbtfmuart8250.c:11894-11902). Это ГИПОТЕЗА, подтверждаемая
  кодом; перед записью обязательно выполните bt-d3-inspect.ps1.

  Скрипт:
    * НЕ трогает Services\QcBluetooth\Parameters и Enum\...\Parameters;
    * НЕ включает/не отключает BT-устройства;
    * НЕ перезапускает службу QcBluetooth и устройства;
    * сохраняет прежние значения в C:\elish\diag\bt-d3-backup.json
      (baseline от первого запуска, история всех запусков);
    * пишет DWORD, проверяет чтением обратно.

  Чтобы драйвер перечитал параметры, нужна перезагрузка ИЛИ disable/enable
  устройств BTH0 (ACPI\QCOM2571\...) и дочернего QCA_SHB\UART_H4_CHE\...
  (команды скрипт только печатает, но не выполняет). Одного Restart-Service
  недостаточно: драйвер читает ключ в DriverDeviceAdd.

.PARAMETER DoNotEnterD3
  Обязательное значение 0 или 1. 0 разрешает вызов
  WdfDeviceAssignS0IdleSettings для PDO; 1 пропускает его
  (qcbtfmuart8250.c:33226,33334).

.PARAMETER RadioRtD2Enabled
  Необязательное значение 0 или 1. Если не указано — существующее значение
  не трогается. 0 переводит политику FDO с D2 на D3
  (qcbtfmuart8250.c:15176-15228); по INF значение по умолчанию 1
  (qcbtfmuart8250.inf:146).

.PARAMETER InstanceId
  Необязательно. Полный InstanceId, суффикс или путь ключа Enum, если
  экземпляров QCOM2571 несколько.

.PARAMETER BackupPath
  По умолчанию C:\elish\diag\bt-d3-backup.json.

.EXAMPLE
  # Предпросмотр: ничего не пишет, backup не создаёт
  & ([scriptblock]::Create((Get-Content -Raw -Encoding UTF8 .\bt-d3-set.ps1))) `
      -DoNotEnterD3 0 -RadioRtD2Enabled 0 -WhatIf

.EXAMPLE
  # Запись
  & ([scriptblock]::Create((Get-Content -Raw -Encoding UTF8 .\bt-d3-set.ps1))) `
      -DoNotEnterD3 0 -RadioRtD2Enabled 0

.NOTES
  Планшет elish, Windows 11 ARM64, Windows PowerShell 5.1, администратор.
  Файл сохранён в UTF-8 с BOM. Скрипт не вызывает exit, чтобы не завершать
  вызывающий сеанс при запуске через scriptblock.
#>
[CmdletBinding(SupportsShouldProcess = $true, ConfirmImpact = 'Medium')]
param(
    [Parameter(Mandatory = $true, Position = 0)]
    [ValidateSet(0, 1)]
    [int]$DoNotEnterD3,

    [ValidateSet(0, 1)]
    [int]$RadioRtD2Enabled = -1,

    [string]$InstanceId,

    [string]$BackupPath = 'C:\elish\diag\bt-d3-backup.json'
)

$ErrorActionPreference = 'Stop'

$script:ClassGuid = '{e0cbf06c-cd8b-4647-bb8a-263b43f0f974}'
$script:ClassRoot = 'HKLM:\SYSTEM\CurrentControlSet\Control\Class\' + $script:ClassGuid
$script:EnumRoot = 'HKLM:\SYSTEM\CurrentControlSet\Enum\ACPI\QCOM2571'
$script:WriteRadio = $PSBoundParameters.ContainsKey('RadioRtD2Enabled')

function Test-Admin {
    try {
        $id = [Security.Principal.WindowsIdentity]::GetCurrent()
        $principal = New-Object Security.Principal.WindowsPrincipal($id)
        return $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
    } catch {
        return $false
    }
}

function Format-RegData {
    param($Value, [string]$Kind)
    if ($null -eq $Value) { return '(null)' }
    switch ($Kind) {
        'DWord' {
            $n = [int64]$Value -band 0xFFFFFFFF
            return ('{0} (0x{1:X8})' -f $n, $n)
        }
        'QWord' {
            $q = [uint64]$Value
            return ('{0} (0x{1:X16})' -f $q, $q)
        }
        'Binary' {
            return (($Value | ForEach-Object { ([int]$_).ToString('x2') }) -join ' ')
        }
        'MultiString' {
            return (($Value | ForEach-Object { '"' + [string]$_ + '"' }) -join ', ')
        }
        default {
            return [string]$Value
        }
    }
}

function Get-DriverKeyPath {
    param([string]$DriverValue)
    if ([string]::IsNullOrWhiteSpace($DriverValue)) { return $null }
    $parts = @($DriverValue.Trim() -split '\\')
    if ($parts.Count -ne 2) { return $null }
    if ($parts[0] -ine $script:ClassGuid) { return $null }
    if ($parts[1] -notmatch '^\d+$') { return $null }
    return ('HKLM:\SYSTEM\CurrentControlSet\Control\Class\{0}\{1}' -f $parts[0], $parts[1])
}

function Get-BtInstances {
    $out = @()
    if (-not (Test-Path -LiteralPath $script:EnumRoot)) { return @() }
    foreach ($inst in @(Get-ChildItem -LiteralPath $script:EnumRoot -ErrorAction Stop)) {
        $props = Get-ItemProperty -LiteralPath $inst.PSPath -ErrorAction SilentlyContinue
        $driver = $null
        $service = $null
        if ($props) {
            $names = @($props.PSObject.Properties.Name)
            if ($names -contains 'Driver') { $driver = [string]$props.Driver }
            if ($names -contains 'Service') { $service = [string]$props.Service }
        }
        $out += [pscustomobject]@{
            InstanceId = 'ACPI\QCOM2571\' + $inst.PSChildName
            Suffix     = $inst.PSChildName
            KeyPath    = ('HKLM:\' + ($inst.Name -replace '^HKEY_LOCAL_MACHINE\\', ''))
            Driver     = $driver
            Service    = $service
        }
    }
    return @($out)
}

function Get-PresentInstanceIds {
    try {
        return @(Get-PnpDevice -PresentOnly -ErrorAction Stop | ForEach-Object { [string]$_.InstanceId })
    } catch {
        return @()
    }
}

function Select-BtInstance {
    param([string]$Requested)
    $all = @(Get-BtInstances)
    if ($all.Count -eq 0) {
        throw 'Экземпляры ACPI\QCOM2571 не найдены. Скрипт запущен не на планшете или BT-устройство отсутствует.'
    }

    $candidates = @($all | Where-Object { $_.Driver -and (Get-DriverKeyPath -DriverValue $_.Driver) })

    if ($Requested) {
        $match = @($all | Where-Object {
            ($_.InstanceId -ieq $Requested) -or
            ($_.Suffix -ieq $Requested) -or
            ($_.KeyPath -ieq $Requested)
        })
        if ($match.Count -eq 0) {
            throw ('Экземпляр "{0}" не найден. Кандидаты: {1}' -f $Requested, (($all | ForEach-Object { $_.InstanceId }) -join ', '))
        }
        $candidates = @($match | Where-Object { $_.Driver })
    } else {
        $byService = @($candidates | Where-Object { $_.Service -ieq 'QcBluetooth' })
        if ($byService.Count -gt 0) { $candidates = $byService }

        if ($candidates.Count -gt 1) {
            $present = @(Get-PresentInstanceIds)
            if ($present.Count -gt 0) {
                $p = @($candidates | Where-Object { $present -contains $_.InstanceId })
                if ($p.Count -eq 1) { $candidates = $p }
            }
        }
    }

    if ($candidates.Count -ne 1) {
        $lines = @($all | ForEach-Object {
            '  {0}  Service={1}  Driver={2}' -f $_.InstanceId, $_.Service, $_.Driver
        }) -join "`r`n"
        throw ("Не удалось однозначно выбрать экземпляр QCOM2571. Укажите -InstanceId.`r`n{0}" -f $lines)
    }
    return $candidates[0]
}

function Get-SubKeyPath {
    param([string]$Path)
    if ($Path -match '^HKLM:\\(.+)$') { return $matches[1] }
    throw ('Ожидался путь HKLM:\..., получено: {0}' -f $Path)
}

function Get-CurrentValue {
    param([string]$Path, [string]$Name)
    $keyExists = Test-Path -LiteralPath $Path
    if (-not $keyExists) {
        return [pscustomobject]@{
            KeyExists = $false
            Exists    = $false
            Kind      = $null
            Value     = $null
            Display   = '(ключ отсутствует)'
        }
    }

    $key = $null
    try {
        $key = Get-Item -LiteralPath $Path -ErrorAction Stop
        if (@($key.GetValueNames()) -contains $Name) {
            $kind = [string]$key.GetValueKind($Name)
            $val = $key.GetValue($Name, $null, [Microsoft.Win32.RegistryValueOptions]::DoNotExpandEnvironmentNames)
            return [pscustomobject]@{
                KeyExists = $true
                Exists    = $true
                Kind      = $kind
                Value     = $val
                Display   = (Format-RegData -Value $val -Kind $kind)
            }
        }
        return [pscustomobject]@{
            KeyExists = $true
            Exists    = $false
            Kind      = $null
            Value     = $null
            Display   = '(нет)'
        }
    } catch {
        throw ('Не удалось прочитать {0}\{1}: {2}' -f $Path, $Name, $_.Exception.Message)
    } finally {
        if ($key) { try { $key.Close() } catch { } }
    }
}

function Convert-RegValueToJson {
    param($Value, [string]$Kind)
    if ($null -eq $Value) { return $null }
    switch ($Kind) {
        'Binary' {
            return [Convert]::ToBase64String([byte[]]$Value)
        }
        'MultiString' {
            return @($Value)
        }
        'DWord' {
            return ([int64]$Value -band 0xFFFFFFFF)
        }
        'QWord' {
            return [string]$Value
        }
        default {
            return [string]$Value
        }
    }
}

function Convert-JsonToRegValue {
    param($Entry)
    $kind = [string]$Entry.kind
    $raw = $Entry.value
    switch ($kind) {
        'DWord' {
            $v = [int64]$raw
            if ($v -gt [int]::MaxValue) { $v = $v - 4294967296 }
            return [int]$v
        }
        'QWord' {
            return [uint64]::Parse([string]$raw)
        }
        'Binary' {
            return [Convert]::FromBase64String([string]$raw)
        }
        'MultiString' {
            if ($null -eq $raw) { return [string[]]@() }
            return [string[]]@($raw)
        }
        'String' {
            if ($null -eq $raw) { return $null }
            return [string]$raw
        }
        'ExpandString' {
            if ($null -eq $raw) { return $null }
            return [string]$raw
        }
        'None' {
            return $null
        }
        default {
            throw ('Неподдерживаемый тип значения в backup: {0}' -f $kind)
        }
    }
}

function Test-SameDword {
    param($Current, [int]$NewValue)
    if (-not $Current.Exists) { return $false }
    if ($Current.Kind -ne 'DWord') { return $false }
    return (([int64]$Current.Value -band 0xFFFFFFFF) -eq [int64]$NewValue)
}

function New-Backup {
    return [pscustomobject]([ordered]@{
        tool        = 'bt-d3-set'
        version     = 1
        computer    = [Environment]::MachineName
        createdUtc  = (Get-Date).ToUniversalTime().ToString('o')
        updatedUtc  = $null
        baseline    = @()
        history     = @()
        lastRun     = $null
        restoredUtc = $null
    })
}

function Ensure-BackupShape {
    param($Obj)
    foreach ($name in @('baseline', 'history')) {
        if (-not ($Obj.PSObject.Properties.Name -contains $name)) {
            $Obj | Add-Member -NotePropertyName $name -NotePropertyValue @()
        } elseif ($null -eq $Obj.$name) {
            $Obj.$name = @()
        }
    }
    foreach ($name in @('lastRun', 'restoredUtc', 'updatedUtc', 'lastRollbackError')) {
        if (-not ($Obj.PSObject.Properties.Name -contains $name)) {
            $Obj | Add-Member -NotePropertyName $name -NotePropertyValue $null
        }
    }
    return $Obj
}

function Read-Backup {
    param([string]$Path)
    if (-not (Test-Path -LiteralPath $Path)) { return $null }
    $raw = Get-Content -LiteralPath $Path -Raw -Encoding UTF8
    if ([string]::IsNullOrWhiteSpace($raw)) { throw ('Backup пуст: {0}' -f $Path) }
    try {
        $obj = $raw | ConvertFrom-Json -ErrorAction Stop
    } catch {
        throw ('Backup не является корректным JSON: {0} ({1})' -f $Path, $_.Exception.Message)
    }
    if ($null -eq $obj) { throw ('Backup не содержит объекта: {0}' -f $Path) }
    if ([string]$obj.tool -ne 'bt-d3-set') {
        throw ('Backup сделан не bt-d3-set (tool="{0}"): {1}' -f $obj.tool, $Path)
    }
    if ([int]$obj.version -ne 1) {
        throw ('Неподдерживаемая версия backup: {0}' -f $obj.version)
    }
    if (-not ($obj.PSObject.Properties.Name -contains 'computer') -or [string]::IsNullOrWhiteSpace([string]$obj.computer)) {
        throw ('Backup без имени компьютера: {0}' -f $Path)
    }
    if ([string]$obj.computer -ine [Environment]::MachineName) {
        throw ('Backup сделан на другом компьютере ({0}), текущий {1}. Не перезаписываю; удалите/переименуйте файл вручную.' -f $obj.computer, [Environment]::MachineName)
    }
    return (Ensure-BackupShape -Obj $obj)
}

function Save-Backup {
    param($Obj, [string]$Path)
    $dir = Split-Path -Parent $Path
    if ($dir -and -not (Test-Path -LiteralPath $dir)) {
        New-Item -ItemType Directory -Force -Path $dir | Out-Null
    }
    $json = $Obj | ConvertTo-Json -Depth 14
    $tmp = $Path + '.tmp'
    $enc = New-Object System.Text.UTF8Encoding($true)
    [IO.File]::WriteAllText($tmp, $json, $enc)
    Move-Item -LiteralPath $tmp -Destination $Path -Force
}

# ---------------------------------------------------------------------------
# Проверки и выбор экземпляра
# ---------------------------------------------------------------------------
$target = Select-BtInstance -Requested $InstanceId
$classKey = Get-DriverKeyPath -DriverValue $target.Driver
if (-not $classKey) {
    throw ('Не удалось вычислить ключ драйвера из Driver="{0}" ({1})' -f $target.Driver, $target.InstanceId)
}
if (-not (Test-Path -LiteralPath $classKey)) {
    throw ('Ключ драйвера не существует: {0}' -f $classKey)
}

$paramsPath = $classKey + '\Parameters'
$subKey = Get-SubKeyPath -Path $paramsPath

Write-Host '=== bt-d3-set ===' -ForegroundColor Green
Write-Host ('Экземпляр:       {0}' -f $target.InstanceId)
Write-Host ('Driver:          {0}' -f $target.Driver)
Write-Host ('Ключ драйвера:   {0}' -f $classKey)
Write-Host ('Parameters:      {0}' -f $paramsPath)
Write-Host ('Backup:          {0}' -f $BackupPath)
if (-not (Test-Path -LiteralPath $paramsPath)) {
    Write-Host 'Примечание: ключ Parameters отсутствует и будет создан при записи (откат удалит созданное).' -ForegroundColor DarkYellow
}

$requests = @()
$requests += [pscustomobject]@{ Name = 'DoNotEnterD3'; Value = [int]$DoNotEnterD3 }
if ($script:WriteRadio) {
    $requests += [pscustomobject]@{ Name = 'RadioRtD2Enabled'; Value = [int]$RadioRtD2Enabled }
} else {
    Write-Host 'RadioRtD2Enabled не указан: существующее значение не изменяется.' -ForegroundColor DarkGray
}

# ---------------------------------------------------------------------------
# Текущие значения и план
# ---------------------------------------------------------------------------
$changes = @()
foreach ($r in $requests) {
    $cur = Get-CurrentValue -Path $paramsPath -Name $r.Name
    $same = Test-SameDword -Current $cur -NewValue $r.Value
    $changes += [pscustomobject]@{
        Name    = $r.Name
        New     = $r.Value
        Current = $cur
        Same    = $same
    }
}

$changedCount = @($changes | Where-Object { -not $_.Same }).Count
$planRows = @()
foreach ($ch in $changes) {
    $curText = $ch.Current.Display
    $action = 'без изменений'
    if (-not $ch.Same) { $action = 'записать' }
    $planRows += [pscustomobject]@{
        Name    = $ch.Name
        Current = $curText
        New     = $ch.New
        Action  = $action
    }
}
Write-Host ''
Write-Host '--- План ---' -ForegroundColor Yellow
Write-Host ($planRows | Format-Table -AutoSize | Out-String -Width 200)

if ($changedCount -eq 0) {
    Write-Host 'Все запрошенные значения уже установлены. Ничего не изменено, backup не создавался.' -ForegroundColor Green
    return
}

if (-not (Test-Admin) -and -not $WhatIfPreference) {
    throw 'Нужен запуск от администратора: запись в HKLM\SYSTEM\CurrentControlSet\Control\Class и backup в C:\elish\diag.'
}

# ---------------------------------------------------------------------------
# Backup baseline (до записи)
# ---------------------------------------------------------------------------
$backup = Read-Backup -Path $BackupPath
if ($null -eq $backup) {
    $backup = New-Backup
} else {
    if ($backup.restoredUtc) {
        # После успешного отката baseline пуст; начинаем новый цикл, историю сохраняем.
        $backup.restoredUtc = $null
        $backup.baseline = @()
        $backup.history = @($backup.history) + @([pscustomobject]([ordered]@{
            ts     = (Get-Date).ToUniversalTime().ToString('o')
            action = 'new-baseline-after-rollback'
        }))
    }
}

foreach ($ch in $changes) {
    $existing = @($backup.baseline | Where-Object {
        ($_.key -ieq $subKey) -and ($_.name -ieq $ch.Name)
    })
    if ($existing.Count -eq 0) {
        $entry = [pscustomobject]([ordered]@{
            hive        = 'HKLM'
            key         = $subKey
            name        = $ch.Name
            keyExisted  = [bool]$ch.Current.KeyExists
            existed     = [bool]$ch.Current.Exists
            kind        = $ch.Current.Kind
            value       = (Convert-RegValueToJson -Value $ch.Current.Value -Kind $ch.Current.Kind)
            capturedUtc = (Get-Date).ToUniversalTime().ToString('o')
        })
        $backup.baseline = @($backup.baseline) + @($entry)
    }
}

$histChanges = @()
foreach ($ch in $changes) {
    $histChanges += [pscustomobject]([ordered]@{
        name    = $ch.Name
        old     = $ch.Current.Value
        oldKind = $ch.Current.Kind
        new     = $ch.New
        same    = $ch.Same
    })
}
$backup.history = @($backup.history) + @([pscustomobject]([ordered]@{
    ts               = (Get-Date).ToUniversalTime().ToString('o')
    action           = 'set'
    instanceId       = $target.InstanceId
    classKey         = $classKey
    paramsPath       = $paramsPath
    doNotEnterD3     = [int]$DoNotEnterD3
    radioRtD2Enabled = $(if ($script:WriteRadio) { [int]$RadioRtD2Enabled } else { $null })
    changes          = @($histChanges)
}))
$backup.updatedUtc = (Get-Date).ToUniversalTime().ToString('o')
$backup.lastRun = [pscustomobject]([ordered]@{
    ts               = $backup.updatedUtc
    instanceId       = $target.InstanceId
    classKey         = $classKey
    paramsPath       = $paramsPath
    doNotEnterD3     = [int]$DoNotEnterD3
    radioRtD2Enabled = $(if ($script:WriteRadio) { [int]$RadioRtD2Enabled } else { $null })
})

# ---------------------------------------------------------------------------
# WhatIf / подтверждение
# ---------------------------------------------------------------------------
$what = 'записать ' + (($changes | Where-Object { -not $_.Same } | ForEach-Object { '{0}={1}' -f $_.Name, $_.New }) -join ', ')
if (-not $PSCmdlet.ShouldProcess($paramsPath, $what)) {
    Write-Host ''
    Write-Host 'WhatIf/отмена: в реестр ничего не записано, backup не создан.' -ForegroundColor Yellow
    return
}

# ---------------------------------------------------------------------------
# Запись
# ---------------------------------------------------------------------------
try {
    Save-Backup -Obj $backup -Path $BackupPath
} catch {
    throw ('Не удалось сохранить backup {0}: {1}. Запись в реестр не начата.' -f $BackupPath, $_.Exception.Message)
}
Write-Host ('Backup сохранён: {0}' -f $BackupPath) -ForegroundColor Green

$key = $null
try {
    $key = [Microsoft.Win32.Registry]::LocalMachine.OpenSubKey($subKey, $true)
    if (-not $key) {
        $key = [Microsoft.Win32.Registry]::LocalMachine.CreateSubKey($subKey)
    }
    if (-not $key) {
        throw ('не удалось открыть/создать ключ {0}' -f $paramsPath)
    }
    foreach ($ch in $changes) {
        if ($ch.Same) { continue }
        $key.SetValue($ch.Name, [int]$ch.New, [Microsoft.Win32.RegistryValueKind]::DWord)
    }
    $key.Flush()
} catch {
    throw ('Не удалось записать {0}: {1}. Backup остался: {2}' -f $paramsPath, $_.Exception.Message, $BackupPath)
} finally {
    if ($key) { try { $key.Close() } catch { } }
}

# ---------------------------------------------------------------------------
# Проверка чтением обратно
# ---------------------------------------------------------------------------
$readRows = @()
foreach ($ch in $changes) {
    if ($ch.Same) {
        $readRows += [pscustomobject]@{
            Name     = $ch.Name
            Old      = $ch.Current.Display
            New      = $ch.New
            ReadBack = '(не менялось)'
            Status   = 'already'
        }
        continue
    }
    $after = Get-CurrentValue -Path $paramsPath -Name $ch.Name
    $ok = ($after.Exists -and ($after.Kind -eq 'DWord') -and (([int64]$after.Value -band 0xFFFFFFFF) -eq [int64]$ch.New))
    $readRows += [pscustomobject]@{
        Name     = $ch.Name
        Old      = $ch.Current.Display
        New      = $ch.New
        ReadBack = $after.Display
        Status   = $(if ($ok) { 'ok' } else { 'ОШИБКА' })
    }
    if (-not $ok) {
        throw ('Read-back не совпал: {0}\{1} = {2}, ожидалось DWORD {3}. Backup: {4}' -f $paramsPath, $ch.Name, $after.Display, $ch.New, $BackupPath)
    }
}

Write-Host ''
Write-Host '--- Результат ---' -ForegroundColor Yellow
Write-Host ($readRows | Format-Table -AutoSize | Out-String -Width 200)

# ---------------------------------------------------------------------------
# Что делать дальше (только печать; ничего не выполняется)
# ---------------------------------------------------------------------------
Write-Host 'Готово. Значения записаны только в ключ драйвера класса Bluetooth.' -ForegroundColor Green
Write-Host ''
Write-Host 'Драйвер читает DoNotEnterD3/RadioRtD2Enabled в DriverDeviceAdd, то есть при загрузке драйвера.' -ForegroundColor Yellow
Write-Host 'Применить изменение можно так (выберите один способ):' -ForegroundColor Yellow
Write-Host '  1) перезагрузка Windows (самый чистый способ);'
Write-Host '  2) disable/enable BTH0 и дочернего QCA_SHB (порядок: сначала disable дочернего и BTH0, затем enable BTH0, затем дочернего):'
Write-Host ('       pnputil /disable-device "{0}"' -f $target.InstanceId)
Write-Host ('       pnputil /enable-device  "{0}"' -f $target.InstanceId)
Write-Host '     InstanceId дочернего QCA_SHB\UART_H4_CHE\... возьмите из bt-d3-inspect.ps1 (раздел PnP-статус).'
Write-Host ''
Write-Host 'Скрипт НЕ включал/не отключал BT-устройства, НЕ перезапускал службу QcBluetooth и НЕ перезагружал систему.' -ForegroundColor Yellow
Write-Host ('Откат: bt-d3-rollback.ps1  (backup: {0})' -f $BackupPath)
