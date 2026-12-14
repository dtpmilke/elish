<#
.SYNOPSIS
    Замер сна на батарее: точка "СТАРТ".

.DESCRIPTION
    Создаёт каталог C:\elish\diag\measure-<метка>, записывает в start.json:
      - время (UTC и локальное);
      - сборку Windows и UBR;
      - состояние батареи из WMI root\wmi (BatteryStatus / BatteryFullChargedCapacity);
      - размер C:\Windows\elishnt.log на момент старта;
      - список отключённых PnP-устройств (файл disabled-pnp.txt).
    Ничего в системе не меняет, кроме создания каталога диагностики.

    Запуск на планшете (PowerShell 5.1, лучше от администратора):
        [scriptblock]::Create((Get-Content -Raw -Encoding UTF8 .\measure-start.ps1)) | Out-Null
        # либо просто: powershell -NoProfile -ExecutionPolicy Bypass -File .\measure-start.ps1
    ВАЖНО: скрипт не использует $PSScriptRoot, поэтому работает и через scriptblock.

.PARAMETER BaseDir
    Каталог диагностики. По умолчанию C:\elish\diag.

.PARAMETER Minutes
    Сколько минут планшет должен пролежать с погашенным экраном (для инструкции).

.PARAMETER Label
    Метка каталога. По умолчанию yyyyMMdd-HHmmss. Недопустимые символы заменяются на "_".

.PARAMETER ElishntLog
    Путь к логу драйвера. По умолчанию C:\Windows\elishnt.log.
#>
param(
    [string]$BaseDir = 'C:\elish\diag',
    [int]$Minutes = 30,
    [string]$Label = '',
    [string]$ElishntLog = 'C:\Windows\elishnt.log'
)

$ErrorActionPreference = 'Continue'
$Inv = [System.Globalization.CultureInfo]::InvariantCulture
$ScriptVersion = '1.0'

function Format-Inv {
    param($Value, [string]$Fmt)
    if ($null -eq $Value) { return '' }
    return $Value.ToString($Fmt, $Inv)
}

function Get-BatteryState {
    # Возвращает суммарные ёмкости по всем батареям (обычно одна).
    # Единицы WMI root\wmi: мВт*ч (mWh).
    $result = [ordered]@{
        available            = $false
        remainingCapacity_mWh = $null
        fullChargeCapacity_mWh = $null
        powerOnline          = $null
        charging             = $null
        discharging          = $null
        voltage_mV           = $null
        instances            = @()
        error                = $null
    }

    $status = @()
    $full   = @()
    try {
        $status = @(Get-CimInstance -Namespace 'root\wmi' -ClassName 'BatteryStatus' -ErrorAction Stop)
    }
    catch {
        $result.error = 'BatteryStatus: ' + $_.Exception.Message
    }
    try {
        $full = @(Get-CimInstance -Namespace 'root\wmi' -ClassName 'BatteryFullChargedCapacity' -ErrorAction Stop)
    }
    catch {
        if ($result.error) { $result.error += '; ' }
        $result.error += 'BatteryFullChargedCapacity: ' + $_.Exception.Message
    }

    if ($status.Count -eq 0 -and $full.Count -eq 0) {
        if (-not $result.error) { $result.error = 'классы WMI не вернули ни одного экземпляра (нет батареи?)' }
        return [pscustomobject]$result
    }

    $rows = @()
    for ($i = 0; $i -lt $status.Count; $i++) {
        $s = $status[$i]
        $rows += [pscustomobject]@{
            instanceName          = [string]$s.InstanceName
            remainingCapacity_mWh = $s.RemainingCapacity
            powerOnline           = $s.PowerOnline
            charging              = $s.Charging
            discharging           = $s.Discharging
            voltage_mV            = $s.Voltage
        }
    }
    $result.instances = $rows

    $rem = @($status | Where-Object { $null -ne $_.RemainingCapacity } | ForEach-Object { [double]$_.RemainingCapacity })
    if ($rem.Count -gt 0) { $result.remainingCapacity_mWh = [int](($rem | Measure-Object -Sum).Sum) }

    $fc = @($full | Where-Object { $null -ne $_.FullChargedCapacity } | ForEach-Object { [double]$_.FullChargedCapacity })
    if ($fc.Count -gt 0) { $result.fullChargeCapacity_mWh = [int](($fc | Measure-Object -Sum).Sum) }

    if ($status.Count -gt 0) {
        $s0 = $status[0]
        if ($null -ne $s0.PowerOnline)  { $result.powerOnline  = [bool]$s0.PowerOnline }
        if ($null -ne $s0.Charging)     { $result.charging     = [bool]$s0.Charging }
        if ($null -ne $s0.Discharging)  { $result.discharging  = [bool]$s0.Discharging }
        if ($null -ne $s0.Voltage)      { $result.voltage_mV   = [int]$s0.Voltage }
    }

    $result.available = ($null -ne $result.remainingCapacity_mWh -or $null -ne $result.fullChargeCapacity_mWh)
    return [pscustomobject]$result
}

function Get-DisabledPnpReport {
    <#
      Основная команда по заданию: pnputil /enum-devices /disabled.
      На проверенной сборке 26300 такого ключа нет, поэтому есть
      прозрачные fallback-варианты:
        1) pnputil /enum-devices /problem 22  (22 = CM_PROB_DISABLED, "Отключено")
        2) Get-PnpDevice | Where Status -eq 'Disabled'
      В файл пишется, какая именно команда дала какой результат.
    #>
    $rep = [ordered]@{
        file    = 'disabled-pnp.txt'
        command = ''
        count   = $null
        notes   = @()
    }
    $parts = New-Object System.Collections.Generic.List[string]
    $parts.Add('# Отключённые PnP-устройства, снято ' + [DateTimeOffset]::Now.ToString('o'))
    $parts.Add('# Формат файла: заголовок "# command:" / "# exit:" / "# note:", далее сырой вывод команды.')
    $parts.Add('')

    $pickedCommand = ''
    $pickedCount = $null
    $pickedOutput = $null

    # 1. Команда из задания.
    $out1 = (& pnputil.exe /enum-devices /disabled 2>&1 | Out-String)
    $code1 = $LASTEXITCODE
    $ok1 = ($code1 -eq 0)
    $parts.Add('# command: pnputil.exe /enum-devices /disabled')
    $parts.Add('# exit: ' + $code1)
    if ($ok1) {
        $parts.Add('# note: команда поддерживается')
        $parts.Add($out1.TrimEnd())
        $pickedCommand = 'pnputil.exe /enum-devices /disabled'
        $pickedCount = ([regex]::Matches($out1, '(?m)^Instance ID:')).Count
    }
    else {
        $parts.Add('# note: команда не поддерживается этой сборкой (вывод похож на справку), см. fallback ниже')
        $parts.Add('# first lines: ' + (($out1 -split "`r?`n" | Select-Object -First 2) -join ' | '))
    }
    $parts.Add('')

    # 2. Fallback: problem code 22.
    if (-not $ok1) {
        $out2 = (& pnputil.exe /enum-devices /problem 22 2>&1 | Out-String)
        $code2 = $LASTEXITCODE
        $ok2 = ($code2 -eq 0)
        $parts.Add('# command: pnputil.exe /enum-devices /problem 22')
        $parts.Add('# exit: ' + $code2)
        if ($ok2) {
            $parts.Add('# note: fallback, 22 = CM_PROB_DISABLED (устройство отключено)')
            $parts.Add($out2.TrimEnd())
            $pickedCommand = 'pnputil.exe /enum-devices /problem 22'
            $pickedCount = ([regex]::Matches($out2, '(?m)^Instance ID:')).Count
        }
        else {
            $parts.Add('# note: fallback тоже не сработал')
            $parts.Add($out2.TrimEnd())
        }
        $parts.Add('')
    }

    # 3. Дополнительно: Get-PnpDevice (может требовать прав; ошибка фиксируется как есть).
    $parts.Add('# command: Get-PnpDevice | Where-Object Status -eq Disabled')
    try {
        $dev = @(Get-PnpDevice -ErrorAction Stop | Where-Object { $_.Status -eq 'Disabled' })
        $parts.Add('# exit: 0')
        $parts.Add('# note: найдено ' + $dev.Count)
        if ($dev.Count -gt 0 -and ($null -eq $pickedCount -or $pickedCount -eq 0)) {
            $pickedCount = $dev.Count
            $parts.Add('# note: count взят из Get-PnpDevice (метки pnputil не распознаны)')
        }
        if ($dev.Count -gt 0) {
            $parts.Add(($dev | Select-Object Status, Class, FriendlyName, InstanceId | Format-Table -AutoSize | Out-String).TrimEnd())
        }
        if (-not $pickedCommand) {
            $pickedCommand = 'Get-PnpDevice | Where-Object Status -eq Disabled'
            $pickedCount = $dev.Count
        }
    }
    catch {
        $parts.Add('# exit: error')
        $parts.Add('# note: ' + $_.Exception.Message)
    }
    $parts.Add('')

    $rep.command = $pickedCommand
    $rep.count = $pickedCount
    if (-not $pickedCommand) {
        $rep.notes += 'ни один способ не дал списка; см. disabled-pnp.txt'
    }

    $rep['text'] = ($parts -join "`r`n")
    return [pscustomobject]$rep
}

# ---------------------------------------------------------------- основной код

$isAdmin = $false
try {
    $id = [Security.Principal.WindowsIdentity]::GetCurrent()
    $pr = New-Object Security.Principal.WindowsPrincipal($id)
    $isAdmin = $pr.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}
catch { }

$cv = Get-ItemProperty -LiteralPath 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion' -ErrorAction SilentlyContinue
$build = ''
$ubr = $null
$productName = ''
$displayVersion = ''
if ($cv) {
    if ($cv.PSObject.Properties['CurrentBuildNumber']) { $build = [string]$cv.CurrentBuildNumber }
    if ($cv.PSObject.Properties['UBR']) { $ubr = [int]$cv.UBR }
    if ($cv.PSObject.Properties['ProductName']) { $productName = [string]$cv.ProductName }
    if ($cv.PSObject.Properties['DisplayVersion']) { $displayVersion = [string]$cv.DisplayVersion }
}

$battery = Get-BatteryState

$logInfo = [ordered]@{
    path      = $ElishntLog
    exists    = $false
    sizeBytes = $null
}
if (Test-Path -LiteralPath $ElishntLog) {
    try {
        $logInfo.exists = $true
        $logInfo.sizeBytes = [long](Get-Item -LiteralPath $ElishntLog -ErrorAction Stop).Length
    }
    catch {
        $logInfo.exists = $false
    }
}

$pnp = Get-DisabledPnpReport

# Каталог: C:\elish\diag\measure-<метка>
if (-not (Test-Path -LiteralPath $BaseDir)) {
    try {
        New-Item -ItemType Directory -Path $BaseDir -Force -ErrorAction Stop | Out-Null
    }
    catch {
        Write-Host ('[!] Не удалось создать ' + $BaseDir + ': ' + $_.Exception.Message)
        return
    }
}

$stamp = Get-Date -Format 'yyyyMMdd-HHmmss'
$label = $Label
if ([string]::IsNullOrWhiteSpace($label)) {
    $label = $stamp
}
else {
    $label = [regex]::Replace($label.Trim(), '[^0-9A-Za-z._-]', '_')
}

$dirName = 'measure-' + $label
$dir = Join-Path $BaseDir $dirName
$n = 2
while (Test-Path -LiteralPath $dir) {
    $dir = Join-Path $BaseDir ($dirName + '-' + $n)
    $n++
}

try {
    New-Item -ItemType Directory -Path $dir -ErrorAction Stop | Out-Null
}
catch {
    Write-Host ('[!] Не удалось создать каталог замера ' + $dir + ': ' + $_.Exception.Message)
    return
}

$startUtc = [DateTime]::UtcNow
$startLocal = [DateTimeOffset]::Now

$pnpPath = Join-Path $dir $pnp.file
try {
    [System.IO.File]::WriteAllText($pnpPath, $pnp.text + "`r`n", [System.Text.UTF8Encoding]::new($true))
}
catch {
    Write-Host ('[!] Не удалось записать ' + $pnpPath + ': ' + $_.Exception.Message)
}

$startObj = [ordered]@{
    schema          = 1
    scriptVersion   = $ScriptVersion
    label           = $label
    dir             = $dir
    startUtc        = $startUtc.ToString('o')
    startLocal      = $startLocal.ToString('o')
    minutesPlanned  = $Minutes
    user            = [Environment]::UserName
    computer        = [Environment]::MachineName
    isAdmin         = $isAdmin
    os              = [ordered]@{
        productName    = $productName
        displayVersion = $displayVersion
        build          = $build
        ubr            = $ubr
        architecture   = $env:PROCESSOR_ARCHITECTURE
    }
    battery         = $battery
    elishntLog      = [ordered]@{
        path      = $ElishntLog
        exists    = [bool]$logInfo.exists
        sizeBytes = $logInfo.sizeBytes
    }
    disabledPnp     = [ordered]@{
        file    = $pnp.file
        command = $pnp.command
        count   = $pnp.count
    }
}

$startJson = $startObj | ConvertTo-Json -Depth 8
try {
    [System.IO.File]::WriteAllText((Join-Path $dir 'start.json'), $startJson + "`r`n", [System.Text.UTF8Encoding]::new($true))
}
catch {
    Write-Host ('[!] Не удалось записать start.json: ' + $_.Exception.Message)
    return
}

# ---------------------------------------------------------------- печать

$ubrText = if ($null -eq $ubr) { 'н/д' } else { [string]$ubr }
$battText = 'н/д'
if ($battery.available) {
    $battText = (Format-Inv $battery.remainingCapacity_mWh '0') + ' / ' + (Format-Inv $battery.fullChargeCapacity_mWh '0') + ' mWh'
    if ($null -ne $battery.powerOnline) { $battText += '; PowerOnline=' + $battery.powerOnline }
}
$logText = 'нет файла'
if ($logInfo.exists) { $logText = (Format-Inv $logInfo.sizeBytes '0') + ' байт' }
$pnpText = 'н/д'
if ($null -ne $pnp.count) { $pnpText = [string]$pnp.count + ' (' + $pnp.command + ')' }
elseif ($pnp.command) { $pnpText = $pnp.command }

Write-Host '============================================================'
Write-Host ' ЗАМЕР СНА НА БАТАРЕЕ: СТАРТ'
Write-Host (' Каталог: ' + $dir)
Write-Host (' Метка:   ' + $startLocal.ToString('yyyy-MM-dd HH:mm:ss zzz') + '  (' + $startUtc.ToString('yyyy-MM-dd HH:mm:ss') + 'Z)')
Write-Host (' Windows: ' + $productName + ' ' + $displayVersion + ', build ' + $build + '.' + $ubrText + ', arch ' + $env:PROCESSOR_ARCHITECTURE)
Write-Host (' Батарея: ' + $battText)
if (-not $battery.available -and $battery.error) { Write-Host ('          WMI: ' + $battery.error) }
Write-Host (' elishnt: ' + $logText)
Write-Host (' PnP:     ' + $pnpText + ' -> ' + $pnp.file)
if (-not $isAdmin) { Write-Host ' [!] Процесс НЕ от администратора: powercfg /sleepstudy и чтение C:\Windows\elishnt.log могут не работать.' }
Write-Host ''
Write-Host ' ДАЛЬШЕ:'
Write-Host '  1. Выньте зарядное устройство и ВСЕ кабели (USB-C, док-станция, внешние диски).'
Write-Host '  2. Погасите экран (кнопка питания или закрытие крышки), планшет не выключайте.'
Write-Host ('  3. Не трогайте планшет не менее ' + $Minutes + ' мин. Затем разбудите его.')
Write-Host '  4. Запустите measure-end.ps1 в PowerShell от администратора:'
Write-Host ('       .\measure-end.ps1 -Dir "' + $dir + '"')
Write-Host ('     (без -Dir будет взят последний каталог measure-* в ' + $BaseDir + ')')
Write-Host '============================================================'
