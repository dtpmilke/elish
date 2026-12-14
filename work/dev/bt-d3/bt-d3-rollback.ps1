#requires -Version 5.1
<#
.SYNOPSIS
  Откатывает DoNotEnterD3 / RadioRtD2Enabled из backup, созданного bt-d3-set.ps1.

.DESCRIPTION
  Читает C:\elish\diag\bt-d3-backup.json, берёт baseline (значения, которые были
  ДО первого запуска bt-d3-set.ps1) и восстанавливает их.

  Жёсткие ограничения безопасности:
    * писать разрешено только в
      HKLM\SYSTEM\CurrentControlSet\Control\Class\{e0cbf06c-...}\<NNNN>\Parameters;
      путь каждой записи проверяется регулярным выражением;
    * скрипт не трогает Services\QcBluetooth, Enum\..., другие ключи класса;
    * не включает/не отключает BT-устройства, не перезапускает службу;
    * не удаляет backup-файл;
    * если ключ Parameters был создан скриптом set и после удаления значений
      пуст — удаляет только этот пустой ключ Parameters.

  После отката нужна перезагрузка или disable/enable BTH0 + QCA_SHB, чтобы
  драйвер перечитал значения. Скрипт печатает команды, но не выполняет их.

.PARAMETER BackupPath
  По умолчанию C:\elish\diag\bt-d3-backup.json.

.PARAMETER KeepBaseline
  Не очищать baseline после успешного отката (повторный откат возможен).
  По умолчанию baseline очищается, чтобы следующий set начал новый цикл.

.EXAMPLE
  & ([scriptblock]::Create((Get-Content -Raw -Encoding UTF8 .\bt-d3-rollback.ps1))) -WhatIf

.EXAMPLE
  & ([scriptblock]::Create((Get-Content -Raw -Encoding UTF8 .\bt-d3-rollback.ps1)))

.NOTES
  Планшет elish, Windows 11 ARM64, Windows PowerShell 5.1, администратор.
  Файл сохранён в UTF-8 с BOM. Скрипт не вызывает exit.
#>
[CmdletBinding(SupportsShouldProcess = $true, ConfirmImpact = 'Medium')]
param(
    [string]$BackupPath = 'C:\elish\diag\bt-d3-backup.json',
    [switch]$KeepBaseline
)

$ErrorActionPreference = 'Stop'

$script:ClassGuid = '{e0cbf06c-cd8b-4647-bb8a-263b43f0f974}'
$script:AllowedKeyRegex = '^SYSTEM\\CurrentControlSet\\Control\\Class\\\{e0cbf06c-cd8b-4647-bb8a-263b43f0f974\}\\\d+\\Parameters$'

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
            $bytes = $Value
            if ($Value -is [string]) {
                try { $bytes = [Convert]::FromBase64String($Value) } catch { $bytes = @() }
            }
            return (($bytes | ForEach-Object { ([int]$_).ToString('x2') }) -join ' ')
        }
        'MultiString' {
            return (($Value | ForEach-Object { '"' + [string]$_ + '"' }) -join ', ')
        }
        default {
            return [string]$Value
        }
    }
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
    foreach ($name in @('lastRun', 'restoredUtc', 'updatedUtc', 'lastRollbackError', 'lastRollbackAt')) {
        if (-not ($Obj.PSObject.Properties.Name -contains $name)) {
            $Obj | Add-Member -NotePropertyName $name -NotePropertyValue $null
        }
    }
    return $Obj
}

function Read-Backup {
    param([string]$Path)
    if (-not (Test-Path -LiteralPath $Path)) {
        throw ('Backup не найден: {0}. Сначала выполните bt-d3-set.ps1.' -f $Path)
    }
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
        throw ('Backup сделан на другом компьютере ({0}), текущий {1}.' -f $obj.computer, [Environment]::MachineName)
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

function Test-ValueEqual {
    param($A, $B, [string]$Kind)
    switch ($Kind) {
        'DWord' {
            return (([int64]$A -band 0xFFFFFFFF) -eq ([int64]$B -band 0xFFFFFFFF))
        }
        'QWord' {
            return ([uint64]$A -eq [uint64]$B)
        }
        'Binary' {
            $bytesA = [byte[]]$A
            $bytesB = [Convert]::FromBase64String([string]$B)
            return ([Convert]::ToBase64String($bytesA) -eq [Convert]::ToBase64String($bytesB))
        }
        'MultiString' {
            return ((@($A) -join "`0") -eq (@($B) -join "`0"))
        }
        default {
            return ([string]$A -eq [string]$B)
        }
    }
}

function Remove-KeyIfEmpty {
    param([string]$SubKey)
    $idx = $SubKey.LastIndexOf('\')
    if ($idx -lt 1) { return }
    $parent = $SubKey.Substring(0, $idx)
    $leaf = $SubKey.Substring($idx + 1)
    $pk = $null
    try {
        $pk = [Microsoft.Win32.Registry]::LocalMachine.OpenSubKey($parent, $true)
        if ($pk) {
            $pk.DeleteSubKey($leaf, $false)
        }
    } catch {
        Write-Warning ('Не удалось удалить пустой ключ {0}: {1}' -f $SubKey, $_.Exception.Message)
    } finally {
        if ($pk) { try { $pk.Close() } catch { } }
    }
}

function Restore-Entry {
    param($Entry)
    $subKey = [string]$Entry.key
    if ($subKey -notmatch $script:AllowedKeyRegex) {
        throw ('Запрещённый путь в backup: "{0}". Разрешён только Class\{1}\<NNNN>\Parameters.' -f $subKey, $script:ClassGuid)
    }
    $name = [string]$Entry.name
    if ([string]::IsNullOrWhiteSpace($name)) {
        throw ('Пустое имя значения в backup для {0}' -f $subKey)
    }

    $existed = [bool]$Entry.existed
    $keyExisted = [bool]$Entry.keyExisted
    $path = 'HKLM:\' + $subKey

    if ($existed) {
        $kind = [string]$Entry.kind
        if ([string]::IsNullOrWhiteSpace($kind)) {
            throw ('В backup нет типа значения для {0}\{1}' -f $subKey, $name)
        }
        $value = Convert-JsonToRegValue -Entry $Entry
        $key = $null
        try {
            $key = [Microsoft.Win32.Registry]::LocalMachine.OpenSubKey($subKey, $true)
            if (-not $key) {
                $key = [Microsoft.Win32.Registry]::LocalMachine.CreateSubKey($subKey)
            }
            if (-not $key) { throw ('не удалось открыть/создать {0}' -f $path) }
            $key.SetValue($name, $value, [Microsoft.Win32.RegistryValueKind]$kind)
            $key.Flush()
        } finally {
            if ($key) { try { $key.Close() } catch { } }
        }
    } else {
        $key = $null
        try {
            $key = [Microsoft.Win32.Registry]::LocalMachine.OpenSubKey($subKey, $true)
            if ($key) {
                if (@($key.GetValueNames()) -contains $name) {
                    $key.DeleteValue($name, $false)
                }
            }
        } finally {
            if ($key) { try { $key.Close() } catch { } }
        }
        $empty = $false
        $check = $null
        try {
            $check = [Microsoft.Win32.Registry]::LocalMachine.OpenSubKey($subKey, $false)
            if ($check) {
                $empty = (($check.ValueCount -eq 0) -and ($check.SubKeyCount -eq 0))
            }
        } finally {
            if ($check) { try { $check.Close() } catch { } }
        }
        if ((-not $keyExisted) -and $empty) {
            Remove-KeyIfEmpty -SubKey $subKey
        }
    }
}

# ---------------------------------------------------------------------------
# Чтение backup и план
# ---------------------------------------------------------------------------
$backup = Read-Backup -Path $BackupPath
$baseline = @($backup.baseline)

Write-Host '=== bt-d3-rollback ===' -ForegroundColor Green
Write-Host ('Backup:  {0}' -f $BackupPath)
Write-Host ('Baseline: {0} записей' -f $baseline.Count)

if ($baseline.Count -eq 0) {
    Write-Host 'Baseline пуст: откатывать нечего (возможно, откат уже выполнялся).' -ForegroundColor Yellow
    if ($backup.restoredUtc) {
        Write-Host ('Последний откат: {0}' -f $backup.restoredUtc)
    }
    return
}

$planRows = @()
foreach ($e in $baseline) {
    $subKey = [string]$e.key
    $name = [string]$e.name
    $path = 'HKLM:\' + $subKey
    $cur = Get-CurrentValue -Path $path -Name $name
    $baseText = '(значение отсутствовало)'
    if ([bool]$e.existed) {
        $baseText = (Format-RegData -Value $e.value -Kind ([string]$e.kind))
    }
    $action = 'восстановить'
    if (-not [bool]$e.existed) { $action = 'удалить значение' }
    $planRows += [pscustomobject]@{
        Key      = $path
        Name     = $name
        Current  = $cur.Display
        Baseline = $baseText
        Action   = $action
    }
}
Write-Host ''
Write-Host '--- План отката ---' -ForegroundColor Yellow
Write-Host ($planRows | Format-Table -AutoSize -Wrap | Out-String -Width 240)

if (-not (Test-Admin) -and -not $WhatIfPreference) {
    throw 'Нужен запуск от администратора: запись в HKLM\SYSTEM\CurrentControlSet\Control\Class.'
}

if (-not $PSCmdlet.ShouldProcess($BackupPath, ('восстановить {0} значений из baseline' -f $baseline.Count))) {
    Write-Host ''
    Write-Host 'WhatIf/отмена: в реестр ничего не записано, backup не изменён.' -ForegroundColor Yellow
    return
}

# ---------------------------------------------------------------------------
# Восстановление
# ---------------------------------------------------------------------------
$errors = @()
$restored = 0
foreach ($e in $baseline) {
    $subKey = [string]$e.key
    $name = [string]$e.name
    $path = 'HKLM:\' + $subKey
    try {
        Restore-Entry -Entry $e
        $after = Get-CurrentValue -Path $path -Name $name
        if ([bool]$e.existed) {
            if (-not $after.Exists) {
                throw ('после отката значение отсутствует: {0}\{1}' -f $path, $name)
            }
            if ($after.Kind -ne [string]$e.kind) {
                throw ('тип после отката {0}, ожидался {1}: {2}\{3}' -f $after.Kind, $e.kind, $path, $name)
            }
            if (-not (Test-ValueEqual -A $after.Value -B $e.value -Kind ([string]$e.kind))) {
                throw ('значение после отката {0}, ожидалось {1}: {2}\{3}' -f $after.Display, (Format-RegData -Value $e.value -Kind ([string]$e.kind)), $path, $name)
            }
        } else {
            if ($after.Exists) {
                throw ('значение не удалилось: {0}\{1} = {2}' -f $path, $name, $after.Display)
            }
        }
        $restored++
    } catch {
        $errors += ('{0}\{1}: {2}' -f $path, $name, $_.Exception.Message)
    }
}

$backup.updatedUtc = (Get-Date).ToUniversalTime().ToString('o')
$backup.lastRollbackAt = $backup.updatedUtc

if ($errors.Count -gt 0) {
    $backup.lastRollbackError = ($errors -join '; ')
    try { Save-Backup -Obj $backup -Path $BackupPath } catch { }
    Write-Host ''
    Write-Host ('ОТКАТ ВЫПОЛНЕН ЧАСТИЧНО: восстановлено {0} из {1}.' -f $restored, $baseline.Count) -ForegroundColor Red
    foreach ($er in $errors) { Write-Host ('  ' + $er) -ForegroundColor Red }
    throw ('Откат неполный; backup сохранён: {0}' -f $BackupPath)
}

$backup.lastRollbackError = $null
$backup.history = @($backup.history) + @([pscustomobject]([ordered]@{
    ts           = $backup.updatedUtc
    action       = 'rollback'
    entries      = @($baseline)
    keepBaseline = [bool]$KeepBaseline
}))
if (-not $KeepBaseline) {
    $backup.baseline = @()
    $backup.restoredUtc = $backup.updatedUtc
}
try {
    Save-Backup -Obj $backup -Path $BackupPath
} catch {
    throw ('Значения восстановлены, но не удалось обновить backup {0}: {1}' -f $BackupPath, $_.Exception.Message)
}

Write-Host ''
Write-Host ('Восстановлено значений: {0} из {1}.' -f $restored, $baseline.Count) -ForegroundColor Green
if (-not $KeepBaseline) {
    Write-Host 'Baseline очищен; следующий bt-d3-set.ps1 начнёт новый цикл.' -ForegroundColor DarkGray
} else {
    Write-Host 'Baseline сохранён (-KeepBaseline).' -ForegroundColor DarkGray
}
Write-Host ('Backup обновлён: {0}' -f $BackupPath)
Write-Host ''
Write-Host 'Чтобы драйвер перечитал значения, нужна перезагрузка или disable/enable BTH0 и QCA_SHB.' -ForegroundColor Yellow
Write-Host 'Скрипт НЕ включал/не отключал устройства и НЕ перезапускал службу QcBluetooth.' -ForegroundColor Yellow
