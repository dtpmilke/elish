#requires -Version 5.1
<#
.SYNOPSIS
  ТОЛЬКО ЧТЕНИЕ: инспекция реестра и PnP-состояния Bluetooth-транспорта QCOM2571
  (qcbtfmuart8250 / QcBluetooth) на планшете elish.

.DESCRIPTION
  Скрипт ничего не пишет: ни в реестр, ни в файлы, ни в службы/устройства.
  Он находит экземпляры ACPI\QCOM2571, вычисляет ключ драйвера
  (PLUGPLAY_REGKEY_DRIVER) по значению Driver из Enum-ключа, выводит:

    * все значения ключа Control\Class\{e0cbf06c-...}\<NNNN>;
    * все значения <NNNN>\Parameters и соседних подразделов;
    * Services\QcBluetooth и Services\QcBluetooth\Parameters;
    * Enum\ACPI\QCOM2571\<inst>, его Parameters, Device Parameters,
      Device Parameters\Parameters и Device Parameters\WDF;
    * PnP-статус BTH0 (QCOM2571), дочернего QCA_SHB\UART_H4_CHE и UR18
      (QCOM2518), включая признак "отключено" (CM_PROB_DISABLED = 22);
    * сводную таблицу DoNotEnterD3 / RadioRtD2Enabled / DynamicSwitch /
      SWInBandSleepEnabled / ExplicitRtsWakeup / BaudRate / IdleInWorkingState
      по всем копиям, чтобы сразу увидеть, лежит ли значение не в том ключе.

  Интерпретация опирается на декомпиляцию qcbtfmuart8250.c:
    - драйвер открывает ключ устройства с PLUGPLAY_REGKEY_DRIVER (параметр 2)
      и подключа "Parameters": строки 11894-11902;
    - DoNotEnterD3 по умолчанию 0, если значение не прочитано: 9998, 11960;
    - DoNotEnterD3 используется в PdoDevD0Entry/PdoDevD0Exit: 33226, 33334;
    - RadioRtD2Enabled выбирает D2/D3 для FDO: 15176-15228.
  Это ГИПОТЕЗА о пути ключа, подтверждаемая кодом, но не снимком реестра
  с планшета. Скрипт как раз и нужен, чтобы получить такой снимок.

.PARAMETER InstanceId
  Необязательно. Полный InstanceId (ACPI\QCOM2571\2&daba3ff&0) или только
  суффикс (2&daba3ff&0), если экземпляров несколько.

.PARAMETER NoPnp
  Не обращаться к Get-PnpDevice/Get-CimInstance (например, если CIM медленный
  или недоступен). Реестровая часть всё равно будет выведена.

.EXAMPLE
  $code = Get-Content -Raw -Encoding UTF8 C:\elish\diag\bt-d3\bt-d3-inspect.ps1
  & ([scriptblock]::Create($code))

.EXAMPLE
  & ([scriptblock]::Create((Get-Content -Raw -Encoding UTF8 .\bt-d3-inspect.ps1))) -NoPnp

.NOTES
  Планшет elish, Windows 11 ARM64, Windows PowerShell 5.1.
  Файл сохранён в UTF-8 с BOM. Запуск возможен без администратора (чтение),
  но часть ключей/свойств PnP может быть недоступна без прав администратора.
#>
[CmdletBinding()]
param(
    [string]$InstanceId,
    [switch]$NoPnp
)

$ErrorActionPreference = 'Stop'

$script:ClassGuid = '{e0cbf06c-cd8b-4647-bb8a-263b43f0f974}'
$script:ClassRoot = 'HKLM:\SYSTEM\CurrentControlSet\Control\Class\' + $script:ClassGuid
$script:EnumAcpi = 'HKLM:\SYSTEM\CurrentControlSet\Enum\ACPI'
$script:EnumQca = 'HKLM:\SYSTEM\CurrentControlSet\Enum\QCA_SHB'
$script:ServiceRoot = 'HKLM:\SYSTEM\CurrentControlSet\Services\QcBluetooth'
$script:BackupDefault = 'C:\elish\diag\bt-d3-backup.json'
$script:Interesting = @(
    'DoNotEnterD3',
    'RadioRtD2Enabled',
    'DynamicSwitch',
    'SWInBandSleepEnabled',
    'ExplicitRtsWakeup',
    'BaudRate',
    'DefaultBaudRate',
    'IsRome',
    'RomeDeepSleepEnabled',
    'IdleInWorkingState',
    'UserControl',
    'IdleTimeout',
    'IdleTimeoutType',
    'EnhancedPowerControlEnable',
    'WlanCoexEnabled'
)

function Test-Admin {
    try {
        $id = [Security.Principal.WindowsIdentity]::GetCurrent()
        $principal = New-Object Security.Principal.WindowsPrincipal($id)
        return $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
    } catch {
        return $false
    }
}

function ConvertTo-IntOrNull {
    param($Value)
    try { return [int64]$Value } catch { return $null }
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

function Get-KeySnapshot {
    param([string]$Path)
    $snap = [pscustomobject]@{
        Path    = $Path
        Exists  = $false
        Values  = @()
        SubKeys = @()
        Error   = $null
    }
    if (-not (Test-Path -LiteralPath $Path)) { return $snap }

    $key = $null
    try {
        $key = Get-Item -LiteralPath $Path -ErrorAction Stop
        $snap.Exists = $true
        $values = @()
        foreach ($name in @($key.GetValueNames() | Sort-Object)) {
            $kind = 'Unknown'
            $val = $null
            try { $kind = [string]$key.GetValueKind($name) } catch { }
            try {
                $val = $key.GetValue($name, $null, [Microsoft.Win32.RegistryValueOptions]::DoNotExpandEnvironmentNames)
            } catch { }
            $values += [pscustomobject]@{
                Name    = $name
                Kind    = $kind
                Value   = $val
                Display = (Format-RegData -Value $val -Kind $kind)
            }
        }
        $snap.Values = @($values)
        $snap.SubKeys = @(
            Get-ChildItem -LiteralPath $Path -ErrorAction SilentlyContinue |
                ForEach-Object { $_.PSChildName } |
                Sort-Object
        )
    } catch {
        $snap.Error = $_.Exception.Message
    } finally {
        if ($key) { try { $key.Close() } catch { } }
    }
    return $snap
}

function Show-KeySnapshot {
    param(
        [string]$Path,
        [string]$Indent = '  ',
        [switch]$HideSubKeys
    )
    $snap = Get-KeySnapshot -Path $Path
    Write-Host ''
    Write-Host ('{0}{1}' -f $Indent, $Path) -ForegroundColor Cyan
    if (-not $snap.Exists) {
        Write-Host ('{0}  [ключ отсутствует]' -f $Indent) -ForegroundColor DarkYellow
        return
    }
    if ($snap.Error) {
        Write-Host ('{0}  [ошибка чтения: {1}]' -f $Indent, $snap.Error) -ForegroundColor Red
    }
    $values = @($snap.Values)
    if ($values.Count -eq 0) {
        Write-Host ('{0}  (значений нет)' -f $Indent)
    } else {
        foreach ($v in $values) {
            Write-Host ('{0}  {1} = {2}  [{3}]' -f $Indent, $v.Name, $v.Display, $v.Kind)
        }
    }
    if (-not $HideSubKeys) {
        $subs = @($snap.SubKeys)
        if ($subs.Count -gt 0) {
            if ($subs.Count -gt 12) {
                $shown = ($subs[0..11] -join ', ')
                Write-Host ('{0}  подключи ({1}): {2}, ...' -f $Indent, $subs.Count, $shown) -ForegroundColor DarkGray
            } else {
                Write-Host ('{0}  подключи: {1}' -f $Indent, ($subs -join ', ')) -ForegroundColor DarkGray
            }
        }
    }
}

function Write-Table {
    param($Rows, [string[]]$Properties)
    $arr = @($Rows)
    if ($arr.Count -eq 0) {
        Write-Host '  (нет)'
        return
    }
    $text = $arr | Format-Table -Property $Properties -AutoSize -Wrap | Out-String -Width 240
    Write-Host $text
}

function Get-RegValue {
    param([string]$Path, [string]$Name)
    if (-not (Test-Path -LiteralPath $Path)) {
        return [pscustomobject]@{ Exists = $false; Name = $Name; Kind = $null; Value = $null; Display = '(нет)' }
    }
    $key = $null
    try {
        $key = Get-Item -LiteralPath $Path -ErrorAction Stop
        if (@($key.GetValueNames()) -contains $Name) {
            $kind = [string]$key.GetValueKind($Name)
            $val = $key.GetValue($Name, $null, [Microsoft.Win32.RegistryValueOptions]::DoNotExpandEnvironmentNames)
            return [pscustomobject]@{
                Exists  = $true
                Name    = $Name
                Kind    = $kind
                Value   = $val
                Display = (Format-RegData -Value $val -Kind $kind)
            }
        }
    } catch {
        return [pscustomobject]@{ Exists = $false; Name = $Name; Kind = $null; Value = $null; Display = '(ошибка чтения)' }
    } finally {
        if ($key) { try { $key.Close() } catch { } }
    }
    return [pscustomobject]@{ Exists = $false; Name = $Name; Kind = $null; Value = $null; Display = '(нет)' }
}

function Get-BtInstances {
    $root = 'HKLM:\SYSTEM\CurrentControlSet\Enum\ACPI\QCOM2571'
    $out = @()
    if (-not (Test-Path -LiteralPath $root)) { return @() }

    foreach ($inst in @(Get-ChildItem -LiteralPath $root -ErrorAction Stop)) {
        $props = Get-ItemProperty -LiteralPath $inst.PSPath -ErrorAction SilentlyContinue
        $driver = $null
        $service = $null
        $desc = $null
        $flags = $null
        if ($props) {
            $names = @($props.PSObject.Properties.Name)
            if ($names -contains 'Driver') { $driver = [string]$props.Driver }
            if ($names -contains 'Service') { $service = [string]$props.Service }
            if ($names -contains 'DeviceDesc') { $desc = [string]$props.DeviceDesc }
            if ($names -contains 'ConfigFlags') { $flags = $props.ConfigFlags }
        }
        $regPath = 'HKLM:\' + ($inst.Name -replace '^HKEY_LOCAL_MACHINE\\', '')
        $out += [pscustomobject]@{
            InstanceId  = 'ACPI\QCOM2571\' + $inst.PSChildName
            Suffix      = $inst.PSChildName
            KeyPath     = $regPath
            Driver      = $driver
            Service     = $service
            DeviceDesc  = $desc
            ConfigFlags = $flags
        }
    }
    return @($out)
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

function Get-ClassKeyInfos {
    $out = @()
    if (-not (Test-Path -LiteralPath $script:ClassRoot)) { return @() }
    foreach ($k in @(Get-ChildItem -LiteralPath $script:ClassRoot -ErrorAction SilentlyContinue)) {
        if ($k.PSChildName -notmatch '^\d+$') { continue }
        $props = Get-ItemProperty -LiteralPath $k.PSPath -ErrorAction SilentlyContinue
        $inf = $null
        $match = $null
        $provider = $null
        $desc = $null
        if ($props) {
            $names = @($props.PSObject.Properties.Name)
            if ($names -contains 'InfPath') { $inf = [string]$props.InfPath }
            if ($names -contains 'MatchingDeviceId') { $match = [string]$props.MatchingDeviceId }
            if ($names -contains 'ProviderName') { $provider = [string]$props.ProviderName }
            if ($names -contains 'DriverDesc') { $desc = [string]$props.DriverDesc }
        }
        $path = 'HKLM:\' + ($k.Name -replace '^HKEY_LOCAL_MACHINE\\', '')
        $out += [pscustomobject]@{
            Name           = $k.PSChildName
            Path           = $path
            InfPath        = $inf
            MatchingDeviceId = $match
            ProviderName   = $provider
            DriverDesc     = $desc
            HasParameters  = (Test-Path -LiteralPath ($path + '\Parameters'))
        }
    }
    return @($out)
}

function Get-EnumInstanceIds {
    param(
        [string]$Root,
        [string]$HardwarePattern,
        [string]$Prefix
    )
    $out = @()
    if (-not (Test-Path -LiteralPath $Root)) { return @() }
    foreach ($hw in @(Get-ChildItem -LiteralPath $Root -ErrorAction SilentlyContinue)) {
        if ($HardwarePattern -and ($hw.PSChildName -notlike $HardwarePattern)) { continue }
        foreach ($inst in @(Get-ChildItem -LiteralPath $hw.PSPath -ErrorAction SilentlyContinue)) {
            $out += ('{0}\{1}\{2}' -f $Prefix, $hw.PSChildName, $inst.PSChildName)
        }
    }
    return @($out)
}

function Get-PnpMaps {
    $result = [pscustomobject]@{
        Pnp      = @{}
        Cim      = @{}
        PnpError = $null
        CimError = $null
    }
    try {
        foreach ($d in @(Get-PnpDevice -ErrorAction Stop)) {
            if ($d.InstanceId) { $result.Pnp[[string]$d.InstanceId] = $d }
        }
    } catch {
        $result.PnpError = $_.Exception.Message
    }
    try {
        foreach ($e in @(Get-CimInstance Win32_PnPEntity -ErrorAction Stop)) {
            if ($e.DeviceID) { $result.Cim[[string]$e.DeviceID] = $e }
        }
    } catch {
        $result.CimError = $_.Exception.Message
    }
    return $result
}

function Get-DeviceState {
    param([string]$Id, $Maps)
    $pnp = $null
    $cim = $null
    if ($Maps.Pnp.ContainsKey($Id)) { $pnp = $Maps.Pnp[$Id] }
    if ($Maps.Cim.ContainsKey($Id)) { $cim = $Maps.Cim[$Id] }

    $status = $null
    $problem = $null
    $name = $null
    $class = $null
    if ($pnp) {
        $status = [string]$pnp.Status
        $class = [string]$pnp.Class
        $name = [string]$pnp.FriendlyName
    }
    if ($cim) {
        if (-not $name) { $name = [string]$cim.Name }
        if ($null -ne $cim.ConfigManagerErrorCode) {
            $problem = [int]$cim.ConfigManagerErrorCode
        }
        if (-not $status) { $status = [string]$cim.Status }
    }
    if (($null -eq $problem) -and $pnp) {
        try {
            $prop = Get-PnpDeviceProperty -InstanceId $Id -KeyName 'DEVPKEY_Device_ProblemCode' -ErrorAction Stop
            if ($null -ne $prop.Data) { $problem = [int]$prop.Data }
        } catch { }
    }

    $text = 'нет данных PnP'
    if ($null -ne $problem) {
        if ($problem -eq 22) {
            $text = 'ОТКЛЮЧЕНО (CM_PROB_DISABLED=22)'
        } elseif ($problem -eq 0) {
            $text = 'включено (CM=0)'
        } else {
            $text = ('проблема (CM={0})' -f $problem)
        }
    } elseif ($status) {
        if ($status -eq 'OK') {
            $text = 'включено (Status=OK)'
        } elseif ($status -eq 'Error') {
            $text = 'ошибка/возможно отключено (Status=Error)'
        } else {
            $text = ('Status={0}' -f $status)
        }
    }

    return [pscustomobject]@{
        InstanceId = $Id
        Name       = $name
        Class      = $class
        Status     = $status
        Problem    = $problem
        State      = $text
    }
}

# ---------------------------------------------------------------------------
# Заголовок
# ---------------------------------------------------------------------------
Write-Host '=== bt-d3-inspect: QCOM2571 / QcBluetooth (ТОЛЬКО ЧТЕНИЕ) ===' -ForegroundColor Green
Write-Host ('Компьютер: {0}; время: {1}' -f [Environment]::MachineName, (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'))
Write-Host ('PowerShell: {0}; администратор: {1}' -f $PSVersionTable.PSVersion, (Test-Admin))
Write-Host ('Класс Bluetooth: {0}' -f $script:ClassGuid)
Write-Host ('Ключ класса:    {0}' -f $script:ClassRoot)
Write-Host ('Backup (для set/rollback): {0}' -f $script:BackupDefault)

# ---------------------------------------------------------------------------
# Экземпляры QCOM2571
# ---------------------------------------------------------------------------
$instances = @(Get-BtInstances)
if ($InstanceId) {
    $instances = @($instances | Where-Object {
        ($_.InstanceId -ieq $InstanceId) -or
        ($_.Suffix -ieq $InstanceId) -or
        ($_.KeyPath -ieq $InstanceId)
    })
}

Write-Host ''
Write-Host '--- Экземпляры ACPI\QCOM2571 ---' -ForegroundColor Yellow
if ($instances.Count -eq 0) {
    Write-Warning 'Экземпляры ACPI\QCOM2571 не найдены (или не совпали с -InstanceId).'
    Write-Host 'Это ожидаемо не на планшете. На планшете проверьте, что BT-устройство присутствует в системе.'
    Write-Host 'Реестровые копии ниже всё равно будут показаны, если они есть.'
} else {
    $rows = @()
    foreach ($i in $instances) {
        $rows += [pscustomobject]@{
            InstanceId = $i.InstanceId
            Service    = $i.Service
            Driver     = $i.Driver
            DeviceDesc = $i.DeviceDesc
            ConfigFlags = $i.ConfigFlags
        }
    }
    Write-Table $rows @('InstanceId', 'Service', 'Driver', 'DeviceDesc', 'ConfigFlags')
}

# ---------------------------------------------------------------------------
# Подробности по каждому экземпляру
# ---------------------------------------------------------------------------
foreach ($inst in $instances) {
    Write-Host ''
    Write-Host ('=== Экземпляр: {0} ===' -f $inst.InstanceId) -ForegroundColor Yellow
    Write-Host ('  ключ Enum: {0}' -f $inst.KeyPath)
    Write-Host ('  Service={0}; DeviceDesc={1}' -f $inst.Service, $inst.DeviceDesc)

    Show-KeySnapshot -Path $inst.KeyPath -Indent '  ' -HideSubKeys
    Show-KeySnapshot -Path ($inst.KeyPath + '\Parameters') -Indent '  '
    Show-KeySnapshot -Path ($inst.KeyPath + '\Device Parameters') -Indent '  '
    Show-KeySnapshot -Path ($inst.KeyPath + '\Device Parameters\Parameters') -Indent '  '
    Show-KeySnapshot -Path ($inst.KeyPath + '\Device Parameters\WDF') -Indent '  ' -HideSubKeys

    $classKey = Get-DriverKeyPath -DriverValue $inst.Driver
    Write-Host ''
    if ($classKey) {
        Write-Host ('  Driver (PLUGPLAY_REGKEY_DRIVER) => {0}' -f $classKey) -ForegroundColor Green
        if (Test-Path -LiteralPath $classKey) {
            Show-KeySnapshot -Path $classKey -Indent '  '
            Show-KeySnapshot -Path ($classKey + '\Parameters') -Indent '  '
            Show-KeySnapshot -Path ($classKey + '\Device Parameters') -Indent '  '
            Show-KeySnapshot -Path ($classKey + '\WDF') -Indent '  '
        } else {
            Write-Warning ('Ключ драйвера не существует: {0}' -f $classKey)
        }
    } else {
        Write-Warning ('Не удалось вычислить ключ драйвера из Driver="{0}"' -f $inst.Driver)
    }
}

# ---------------------------------------------------------------------------
# Все ключи класса Bluetooth (на случай неверного NNNN)
# ---------------------------------------------------------------------------
Write-Host ''
Write-Host ('--- Все ключи класса {0} ---' -f $script:ClassGuid) -ForegroundColor Yellow
$classInfos = @(Get-ClassKeyInfos)
Write-Table $classInfos @('Name', 'InfPath', 'MatchingDeviceId', 'ProviderName', 'DriverDesc', 'HasParameters')

# ---------------------------------------------------------------------------
# Служба QcBluetooth
# ---------------------------------------------------------------------------
Write-Host ''
Write-Host '--- Служба QcBluetooth ---' -ForegroundColor Yellow
try {
    $svc = Get-Service -Name 'QcBluetooth' -ErrorAction Stop
    Write-Host ('  Состояние: {0}; StartType: {1}' -f $svc.Status, $svc.StartType)
} catch {
    Write-Host ('  Служба не найдена или недоступна: {0}' -f $_.Exception.Message) -ForegroundColor DarkYellow
}
Show-KeySnapshot -Path $script:ServiceRoot -Indent '  ' -HideSubKeys
Show-KeySnapshot -Path ($script:ServiceRoot + '\Parameters') -Indent '  '

# ---------------------------------------------------------------------------
# PnP-статус
# ---------------------------------------------------------------------------
Write-Host ''
Write-Host '--- PnP-статус BT и UART ---' -ForegroundColor Yellow
$ids = @()
$ids += Get-EnumInstanceIds -Root $script:EnumAcpi -HardwarePattern 'QCOM2571*' -Prefix 'ACPI'
$ids += Get-EnumInstanceIds -Root $script:EnumAcpi -HardwarePattern 'QCOM2518*' -Prefix 'ACPI'
$ids += Get-EnumInstanceIds -Root $script:EnumQca -HardwarePattern '*' -Prefix 'QCA_SHB'

if ($NoPnp) {
    Write-Host '  -NoPnp: опрос Get-PnpDevice/Get-CimInstance пропущен.' -ForegroundColor DarkYellow
    Write-Table (@($ids | ForEach-Object { [pscustomobject]@{ InstanceId = $_; State = 'PnP не опрашивался' } })) @('InstanceId', 'State')
} else {
    $maps = Get-PnpMaps
    foreach ($id in @($maps.Pnp.Keys)) {
        if (($id -like 'ACPI\QCOM2571*') -or ($id -like 'ACPI\QCOM2518*') -or ($id -like 'QCA_SHB*')) {
            $ids += $id
        }
    }
    $ids = @($ids | Select-Object -Unique)
    if ($maps.PnpError) {
        Write-Host ('  Get-PnpDevice: {0}' -f $maps.PnpError) -ForegroundColor DarkYellow
    }
    if ($maps.CimError) {
        Write-Host ('  Get-CimInstance: {0}' -f $maps.CimError) -ForegroundColor DarkYellow
    }
    $rows = @()
    foreach ($id in $ids) {
        $rows += Get-DeviceState -Id $id -Maps $maps
    }
    Write-Table $rows @('InstanceId', 'Name', 'Class', 'Status', 'Problem', 'State')

    $bt = @($maps.Pnp.Values | Where-Object { $_.Class -eq 'Bluetooth' })
    if ($bt.Count -gt 0) {
        Write-Host ''
        Write-Host '  Устройства класса Bluetooth (Get-PnpDevice):' -ForegroundColor DarkGray
        $btRows = @()
        foreach ($d in $bt) {
            $st = Get-DeviceState -Id ([string]$d.InstanceId) -Maps $maps
            $btRows += [pscustomobject]@{
                InstanceId = $d.InstanceId
                FriendlyName = $d.FriendlyName
                Status = $d.Status
                State = $st.State
            }
        }
        Write-Table $btRows @('InstanceId', 'FriendlyName', 'Status', 'State')
    }
}

# ---------------------------------------------------------------------------
# Сводка: интересные значения во всех копиях
# ---------------------------------------------------------------------------
Write-Host ''
Write-Host '--- Сводка ключевых значений по всем копиям ---' -ForegroundColor Yellow
$sources = @()
foreach ($inst in $instances) {
    $classKey = Get-DriverKeyPath -DriverValue $inst.Driver
    if ($classKey) {
        $sources += [pscustomobject]@{ Role = 'class NNNN'; Path = $classKey }
        $sources += [pscustomobject]@{ Role = 'class NNNN\Parameters'; Path = ($classKey + '\Parameters') }
        $sources += [pscustomobject]@{ Role = 'class NNNN\WDF'; Path = ($classKey + '\WDF') }
    }
    $sources += [pscustomobject]@{ Role = 'Enum instance'; Path = $inst.KeyPath }
    $sources += [pscustomobject]@{ Role = 'Enum instance\Parameters'; Path = ($inst.KeyPath + '\Parameters') }
    $sources += [pscustomobject]@{ Role = 'Enum Device Parameters'; Path = ($inst.KeyPath + '\Device Parameters') }
    $sources += [pscustomobject]@{ Role = 'Enum Device Parameters\Parameters'; Path = ($inst.KeyPath + '\Device Parameters\Parameters') }
    $sources += [pscustomobject]@{ Role = 'Enum Device Parameters\WDF'; Path = ($inst.KeyPath + '\Device Parameters\WDF') }
}
foreach ($ci in $classInfos) {
    $sources += [pscustomobject]@{ Role = 'class (scan)'; Path = $ci.Path }
    $sources += [pscustomobject]@{ Role = 'class (scan)\Parameters'; Path = ($ci.Path + '\Parameters') }
}
$sources += [pscustomobject]@{ Role = 'service'; Path = $script:ServiceRoot }
$sources += [pscustomobject]@{ Role = 'service\Parameters'; Path = ($script:ServiceRoot + '\Parameters') }

foreach ($id in @(Get-EnumInstanceIds -Root $script:EnumAcpi -HardwarePattern 'QCOM2518*' -Prefix 'ACPI')) {
    $p = 'HKLM:\SYSTEM\CurrentControlSet\Enum\' + $id
    $sources += [pscustomobject]@{ Role = 'UR18 instance'; Path = $p }
    $sources += [pscustomobject]@{ Role = 'UR18 Device Parameters\WDF'; Path = ($p + '\Device Parameters\WDF') }
}

$sources = @($sources | Sort-Object -Property Path -Unique)

$resolvedParams = $null
if ($instances.Count -gt 0) {
    $ck = Get-DriverKeyPath -DriverValue $instances[0].Driver
    if ($ck) { $resolvedParams = $ck + '\Parameters' }
}

$rows = @()
foreach ($src in $sources) {
    $snap = Get-KeySnapshot -Path $src.Path
    if (-not $snap.Exists) { continue }
    foreach ($v in @($snap.Values)) {
        if ($script:Interesting -contains $v.Name) {
            $verdict = ''
            if (($v.Name -eq 'DoNotEnterD3') -or ($v.Name -eq 'RadioRtD2Enabled') -or ($v.Name -eq 'DynamicSwitch')) {
                if ($resolvedParams -and ($src.Path -ieq $resolvedParams)) {
                    $verdict = 'читается драйвером (по коду)'
                } else {
                    $verdict = 'копия; драйвер не читает (гипотеза)'
                }
            }
            $rows += [pscustomobject]@{
                Role    = $src.Role
                Key     = $src.Path
                Name    = $v.Name
                Value   = $v.Display
                Kind    = $v.Kind
                Verdict = $verdict
            }
        }
    }
}
Write-Table $rows @('Role', 'Key', 'Name', 'Value', 'Kind', 'Verdict')

# ---------------------------------------------------------------------------
# Итоговая интерпретация
# ---------------------------------------------------------------------------
Write-Host ''
Write-Host '--- Ключевой итог ---' -ForegroundColor Yellow
if ($resolvedParams) {
    Write-Host ('  Ключ, который читает драйвер (ГИПОТЕЗА по коду): {0}' -f $resolvedParams) -ForegroundColor Green
    $dne = Get-RegValue -Path $resolvedParams -Name 'DoNotEnterD3'
    $radio = Get-RegValue -Path $resolvedParams -Name 'RadioRtD2Enabled'
    $dyn = Get-RegValue -Path $resolvedParams -Name 'DynamicSwitch'

    if ($dne.Exists) {
        $dv = ConvertTo-IntOrNull -Value $dne.Value
        if ($null -eq $dv) {
            Write-Host ('  DoNotEnterD3 = {0} [{1}] — значение не число, интерпретация невозможна.' -f $dne.Display, $dne.Kind) -ForegroundColor DarkYellow
        } elseif (($dv -band 0xFFFFFFFF) -ne 0) {
            Write-Host ('  DoNotEnterD3 = {0} [{1}] => PDO не получает S0-idle: WdfDeviceAssignS0IdleSettings пропускается (qcbtfmuart8250.c:33226,33334).' -f $dne.Display, $dne.Kind)
        } else {
            Write-Host ('  DoNotEnterD3 = {0} [{1}] => PDO получает S0-idle настройки при переходе из/в D3 (DxState=D2 в D0Entry, D3 в D0Exit).' -f $dne.Display, $dne.Kind)
        }
    } else {
        Write-Host '  DoNotEnterD3 ОТСУТСТВУЕТ в ключе драйвера => эффективное значение 0 (инициализация 0: qcbtfmuart8250.c:9998; ошибка чтения: 11960).'
        Write-Host '  То есть установка DoNotEnterD3=0 сама по себе, скорее всего, НИЧЕГО не изменит: значение уже эффективно 0.'
    }

    if ($radio.Exists) {
        $rv = ConvertTo-IntOrNull -Value $radio.Value
        if ($null -eq $rv) {
            Write-Host ('  RadioRtD2Enabled = {0} [{1}] — значение не число.' -f $radio.Display, $radio.Kind) -ForegroundColor DarkYellow
        } elseif (($rv -band 0xFFFFFFFF) -eq 0) {
            Write-Host ('  RadioRtD2Enabled = {0} => FDO DxState=D3 (qcbtfmuart8250.c:15226-15227).' -f $radio.Display)
        } else {
            Write-Host ('  RadioRtD2Enabled = {0} => FDO DxState=D2 (qcbtfmuart8250.c:15189).' -f $radio.Display)
        }
        Write-Host '  Примечание: в FdoSetIdleSettings поле Enabled в обеих ветках = 0 (WdfFalse, :15229-15232); возможно, S0-idle FDO отключён, и RadioRtD2Enabled меняет только неиспользуемый DxState. Это проверяется экспериментом.'
    } else {
        Write-Host '  RadioRtD2Enabled ОТСУТСТВУЕТ => по INF значение по умолчанию 1 (qcbtfmuart8250.inf:146), то есть FDO DxState=D2.'
    }
    if ($dyn.Exists) {
        Write-Host ('  DynamicSwitch = {0} (INF: 0; при 0 и RadioRtD2Enabled!=0 FDO выбирает D2).' -f $dyn.Display)
    }

    $wrong = @($rows | Where-Object {
        ($_.Name -eq 'DoNotEnterD3') -and ($_.Key -ine $resolvedParams)
    })
    if ($wrong.Count -gt 0) {
        Write-Host ''
        Write-Host '  DoNotEnterD3 найден ЕЩЁ И В ДРУГИХ ключах (драйвер их не читает — гипотеза):' -ForegroundColor DarkYellow
        foreach ($w in $wrong) {
            Write-Host ('    {0}: {1}' -f $w.Key, $w.Value)
        }
    }

    Write-Host ''
    Write-Host '  Дальнейшие шаги (не выполняются этим скриптом):' -ForegroundColor Yellow
    $dneInt = $null
    if ($dne.Exists) { $dneInt = ConvertTo-IntOrNull -Value $dne.Value }
    $dneIsZero = ((-not $dne.Exists) -or (($null -ne $dneInt) -and (($dneInt -band 0xFFFFFFFF) -eq 0)))
    if ($dneIsZero) {
        Write-Host '    DoNotEnterD3 уже эффективно 0. Основной рычаг для D3 — RadioRtD2Enabled=0:'
        Write-Host '      bt-d3-set.ps1 -DoNotEnterD3 0 -RadioRtD2Enabled 0 -WhatIf'
        Write-Host '      bt-d3-set.ps1 -DoNotEnterD3 0 -RadioRtD2Enabled 0'
    } else {
        Write-Host '    bt-d3-set.ps1 -DoNotEnterD3 0 -RadioRtD2Enabled 0 -WhatIf'
        Write-Host '    bt-d3-set.ps1 -DoNotEnterD3 0 -RadioRtD2Enabled 0'
    }
    Write-Host '    Затем перезагрузка (или disable/enable BTH0 и QCA_SHB), замер сна и откат.'
} else {
    Write-Host '  Ключ драйвера не вычислен: экземпляр QCOM2571/значение Driver не найдены.' -ForegroundColor DarkYellow
    Write-Host '  Проверьте, что скрипт запущен на планшете и BT-устройство присутствует в системе.'
}

Write-Host ''
Write-Host '=== Конец bt-d3-inspect (ничего не изменено) ===' -ForegroundColor Green
