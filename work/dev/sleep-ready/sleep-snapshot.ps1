#requires -Version 5.1
<#
.SYNOPSIS
  Read-only снимок состояния сна/питания elish в одну папку.

.DESCRIPTION
  Ничего не меняет: только powercfg, журналы, реестр, файлы логов и ETW-сессии.
  Собирает:
    powercfg /a, /requests, /lastwake, /devicequery wake_armed
    powercfg /q SCHEME_CURRENT (+ SUB_SLEEP/SUB_VIDEO), /sleepstudy
    Kernel-Power 506/507 (и 41/42/107/109 для контекста)
    nvtbb.log + хвост + число 'fw wdt reset'
    elishsleepst Sleep_* (счётчики AOSS/RPMh)
    события qcwlan и BT
    активные ETW-сессии, статус провайдера qcpep
    bcdedit /enum {current} (debug/testigning — для годности замера)
    reg query QcBluetooth (service-копия DoNotEnterD3)
  В конце печатает краткую сводку в консоль и summary.txt.

.PARAMETER OutDir
  Папка снимка. По умолчанию C:\elish\diag\sleep-snapshot-<yyyyMMdd-HHmmss>.

.PARAMETER Hours
  Глубина событий/журналов, часов. По умолчанию 24.

.PARAMETER SkipSleepStudy
  Не запускать powercfg /sleepstudy (быстрый снимок; sleepstudy может идти десятки секунд).

.PARAMETER Apply
  Принят для единообразия с остальными скриптами и ИГНОРИРУЕТСЯ: снимок всегда read-only.

.EXAMPLE
  & ([scriptblock]::Create((Get-Content -Raw -Encoding UTF8 C:\elish\pkg\sleep-ready\sleep-snapshot.ps1)))

.NOTES
  Планшет elish, Windows 11 ARM64, Windows PowerShell 5.1, администратор.
  Файл сохранён в UTF-8 с BOM.
#>
[CmdletBinding()]
param(
    [string]$OutDir = '',
    [int]$Hours = 24,
    [switch]$SkipSleepStudy,
    [switch]$Apply
)

$ErrorActionPreference = 'Continue'
$tool = 'sleep-snapshot'
$ts = Get-Date -Format 'yyyyMMdd-HHmmss'
if (-not $OutDir) { $OutDir = Join-Path 'C:\elish\diag' ("sleep-snapshot-{0}" -f $ts) }
$script:Summary = New-Object System.Collections.ArrayList
$script:Utf8Bom = New-Object System.Text.UTF8Encoding($true)
$t = ''
$aosd = ''
$cxsd = ''
$ddr = ''
$valid = ''
$resets = ''
$nvt = ''

function S([string]$Message) {
    $line = "{0} {1}" -f (Get-Date -Format 'yyyy-MM-dd HH:mm:ss'), $Message
    Write-Host $line
    [void]$script:Summary.Add($line)
}

function Save-Text([string]$Name, [string]$Text) {
    $p = Join-Path $OutDir $Name
    [IO.File]::WriteAllText($p, $Text, $script:Utf8Bom)
}

function Save-Cmd([string]$Name, [string]$Exe, [string[]]$Arguments) {
    $out = ''
    $code = $null
    try {
        $out = (& $Exe @Arguments 2>&1 | Out-String)
        $code = $LASTEXITCODE
    } catch {
        $out = "ERROR: $_"
        $code = -1
    }
    Save-Text $Name ("# {0} {1}`r`n# exit={2}`r`n{3}" -f $Exe, ($Arguments -join ' '), $code, $out)
    return [pscustomobject]@{ Code = $code; Text = $out }
}

function Save-Lines([string]$Name, [string[]]$Lines) {
    Save-Text $Name (($Lines -join "`r`n") + "`r`n")
}

function Save-Events([string]$Name, [int[]]$Ids, [string]$Provider = '') {
    $filter = @{ LogName = 'System'; StartTime = (Get-Date).AddHours(-1 * $Hours) }
    if ($Ids -and $Ids.Count -gt 0) { $filter['Id'] = $Ids }
    if ($Provider) { $filter['ProviderName'] = $Provider }
    try {
        $ev = @(Get-WinEvent -FilterHashtable $filter -MaxEvents 1000 -ErrorAction Stop)
    } catch {
        $ev = @()
    }
    if ($ev.Count -eq 0) {
        Save-Lines $Name @("# события не найдены: Id=$($Ids -join ','), provider='$Provider', hours=$Hours")
        return @()
    }
    $ev = @($ev | Sort-Object TimeCreated)
    $rows = $ev | Select-Object TimeCreated, Id, ProviderName, LevelDisplayName, @{ n = 'Message'; e = { (($_.Message -split "`n")[0]).Trim() } }
    $rows | Export-Csv -LiteralPath (Join-Path $OutDir $Name) -NoTypeInformation -Encoding UTF8
    return $ev
}

function Read-RegSleep {
    $key = 'HKLM:\SYSTEM\CurrentControlSet\Services\elishsleepst'
    if (-not (Test-Path -LiteralPath $key)) {
        Save-Lines 'sleepst.txt' @('elishsleepst: ключ службы не найден')
        return $null
    }
    $p = Get-ItemProperty -LiteralPath $key -ErrorAction SilentlyContinue
    if (-not $p) {
        Save-Lines 'sleepst.txt' @('elishsleepst: не удалось прочитать параметры')
        return $null
    }
    $rows = @()
    foreach ($prop in @($p.PSObject.Properties | Where-Object { $_.Name -like 'Sleep_*' })) {
        $rows += [pscustomobject]@{ Name = $prop.Name; Value = $prop.Value }
    }
    if ($rows.Count -eq 0) {
        Save-Lines 'sleepst.txt' @('elishsleepst: значений Sleep_* нет')
        return $p
    }
    $rows | Export-Csv -LiteralPath (Join-Path $OutDir 'sleepst.csv') -NoTypeInformation -Encoding UTF8
    Save-Lines 'sleepst.txt' @($rows | ForEach-Object { "{0} = {1}" -f $_.Name, $_.Value })
    return $p
}

function Format-Ft([object]$Ft) {
    try {
        if ($null -eq $Ft) { return '' }
        return [DateTime]::FromFileTimeUtc([int64]$Ft).ToLocalTime().ToString('yyyy-MM-dd HH:mm:ss')
    } catch { return '' }
}

# 0) Папка и шапка
try {
    New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
} catch {
    Write-Host "ERROR: не удалось создать $OutDir : $_"
    exit 1
}
$header = @(
    "# $tool $ts",
    "# computer=$env:COMPUTERNAME user=$env:USERDOMAIN\$env:USERNAME",
    "# OutDir=$OutDir Hours=$Hours SkipSleepStudy=$SkipSleepStudy",
    "# read-only: изменения в систему не вносятся"
)
Save-Lines 'README.txt' $header
S "start $tool -> $OutDir (read-only)"
if ($Apply) { S 'NOTE: -Apply передан, но снимок всегда read-only; параметр игнорируется.' }
$id = [Security.Principal.WindowsIdentity]::GetCurrent()
$principal = New-Object Security.Principal.WindowsPrincipal($id)
if (-not $principal.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
    S 'WARN: процесс не администратор; powercfg /requests, sleepstudy и часть журналов могут быть неполными'
}

$os = Get-CimInstance Win32_OperatingSystem -ErrorAction SilentlyContinue
if ($os) {
    Save-Lines 'system.txt' @(
        "Caption=$($os.Caption)",
        "Version=$($os.Version)",
        "BuildNumber=$($os.BuildNumber)",
        "LastBootUpTime=$($os.LastBootUpTime)",
        "TotalVisibleMemorySize=$($os.TotalVisibleMemorySize)",
        "FreePhysicalMemory=$($os.FreePhysicalMemory)"
    )
    S "boot=$($os.LastBootUpTime) build=$($os.BuildNumber)"
}

# 1) powercfg
$pa = Save-Cmd 'powercfg-a.txt' 'powercfg.exe' @('/a')
$pr = Save-Cmd 'requests.txt' 'powercfg.exe' @('/requests')
$lw = Save-Cmd 'lastwake.txt' 'powercfg.exe' @('/lastwake')
$wa = Save-Cmd 'wake-armed.txt' 'powercfg.exe' @('/devicequery', 'wake_armed')
$as = Save-Cmd 'active-scheme.txt' 'powercfg.exe' @('/getactivescheme')

$null = Save-Cmd 'power-scheme-full.txt' 'powercfg.exe' @('/q', 'SCHEME_CURRENT')
$null = Save-Cmd 'power-sleep.txt' 'powercfg.exe' @('/q', 'SCHEME_CURRENT', 'SUB_SLEEP')
$null = Save-Cmd 'power-video.txt' 'powercfg.exe' @('/q', 'SCHEME_CURRENT', 'SUB_VIDEO')

# 2) BCD: debug/testigning — критично для годности замера.
# На этой port-сборке BCD может лежать на ESP S:; audit-снимок снимал именно /store S:\...
$bcd = Save-Cmd 'bcd-current.txt' 'bcdedit.exe' @('/enum', '{current}')
$bcdSource = 'default'
if ($bcd.Code -ne 0) {
    $bcd = Save-Cmd 'bcd-current.txt' 'bcdedit.exe' @('/store', 'S:\EFI\Microsoft\Boot\BCD', '/enum', 'all', '/v')
    $bcdSource = 'store S:'
    if ($bcd.Code -ne 0) {
        $bcd = Save-Cmd 'bcd-all.txt' 'bcdedit.exe' @('/enum', 'all', '/v')
        $bcdSource = 'enum all'
    }
}
$debugLine = @($bcd.Text -split "`r?`n" | Where-Object { $_ -match '^\s*debug\s' })
$testLine = @($bcd.Text -split "`r?`n" | Where-Object { $_ -match '^\s*testsigning\s' })
S "BCD: source=$bcdSource exit=$($bcd.Code)"
if ($debugLine.Count -gt 0) { S ("BCD: " + (($debugLine | ForEach-Object { $_.Trim() }) -join '; ')) }
if ($testLine.Count -gt 0) { S ("BCD: " + (($testLine | ForEach-Object { $_.Trim() }) -join '; ')) }

# 3) sleepstudy
$html = Join-Path $OutDir 'sleepstudy.html'
if (-not $SkipSleepStudy) {
    S 'sleepstudy: запуск (может занять десятки секунд)...'
    $ss = Save-Cmd 'sleepstudy-cmd.txt' 'powercfg.exe' @('/sleepstudy', '/output', $html)
    if ((-not (Test-Path -LiteralPath $html)) -and $ss.Code -ne 0) {
        S "sleepstudy: НЕ создан (exit=$($ss.Code)); см. sleepstudy-cmd.txt"
    } elseif (Test-Path -LiteralPath $html) {
        S ("sleepstudy: " + (Get-Item -LiteralPath $html).Length + ' байт')
    }
} else {
    Save-Lines 'sleepstudy-skipped.txt' @('sleepstudy пропущен по -SkipSleepStudy')
    S 'sleepstudy: пропущен (-SkipSleepStudy)'
}

# 4) Kernel-Power 506/507 (+ контекст 41/42/107/109)
$ev506 = Save-Events 'kernel-power-506-507.csv' @(506, 507)
$ev41 = Save-Events 'kernel-power-41-42-107-109.csv' @(41, 42, 107, 109)
S "Kernel-Power 506/507: $($ev506.Count) событий; 41/42/107/109: $($ev41.Count)"

# 5) nvtbb
$nvtCandidates = @('C:\elish\nvtbb.log', 'C:\Windows\nvtbb.log')
$nvt = $nvtCandidates | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
if ($nvt) {
    try {
        Copy-Item -LiteralPath $nvt -Destination (Join-Path $OutDir 'nvtbb.log') -Force -ErrorAction Stop
        $tail = @(Get-Content -LiteralPath $nvt -Tail 300 -ErrorAction Stop)
        Save-Lines 'nvtbb-tail.txt' $tail
        $all = @(Get-Content -LiteralPath $nvt -ErrorAction Stop)
        $resets = @($all | Where-Object { $_ -match 'fw wdt reset' }).Count
        Save-Lines 'nvtbb-resets.txt' @("file=$nvt", "lines=$($all.Count)", "fw_wdt_reset=$resets")
        S "nvtbb: $nvt, строк=$($all.Count), 'fw wdt reset'=$resets"
    } catch {
        Save-Lines 'nvtbb-error.txt' @("ERROR: $_")
        S "nvtbb: ошибка чтения $nvt : $_"
    }
} else {
    Save-Lines 'nvtbb-missing.txt' @('nvtbb.log не найден ни в C:\elish, ни в C:\Windows')
    S 'nvtbb: лог не найден'
}

# 6) elishsleepst
$sleep = Read-RegSleep
if ($sleep) {
    $t = Format-Ft $sleep.Sleep_T
    $aosd = $sleep.Sleep_aosd_Count
    $cxsd = $sleep.Sleep_cxsd_Count
    $ddr = $sleep.Sleep_ddr_Count
    $valid = $sleep.Sleep_apss_Valid
    S "elishsleepst: T=$t aosd=$aosd cxsd=$cxsd ddr=$ddr apssValid=$valid"
} else {
    S 'elishsleepst: параметры недоступны'
}

# 7) события qcwlan и BT
$evWlan = Save-Events 'events-qcwlan.csv' @() 'qcwlan'
$btProviders = @('QcBluetooth', 'BTHUSB', 'BTHPORT', 'Microsoft-Windows-Bluetooth-BthLEEnum', 'Microsoft-Windows-Bluetooth-BthMini')
$btAll = @()
foreach ($bp in $btProviders) {
    $btAll += @(Save-Events ("events-bt-{0}.csv" -f ($bp -replace '[^A-Za-z0-9_.-]', '_')) @() $bp)
}
S "события: qcwlan=$($evWlan.Count), BT=$($btAll.Count) (по провайдерам — events-bt-*.csv)"

# 8) активные ETW и qcpep provider
$etw = Save-Cmd 'etw-active.txt' 'logman.exe' @('query', '-ets')
$etwCount = @($etw.Text -split "`r?`n" | Where-Object { $_.Trim() -and $_ -notmatch '^(Microsoft|Data Collector|Коллекция|The command|Команда|$)' }).Count
S "ETW active: строк=$etwCount (etw-active.txt)"
$null = Save-Cmd 'qcpep-provider.txt' 'logman.exe' @('query', 'providers', '{67627082-C357-4747-B8A1-93CC9718AA95}')

# 9) QcBluetooth service-копия (read-only, без записи)
$null = Save-Cmd 'reg-qcbt-service.txt' 'reg.exe' @('query', 'HKLM\SYSTEM\CurrentControlSet\Services\QcBluetooth', '/s')

# 10) Сводка
$summaryLines = @($script:Summary)
$summaryLines += ''
$summaryLines += "OutDir=$OutDir"
$summaryLines += "sleepstudy=$((Test-Path -LiteralPath $html))"
$summaryLines += "KernelPower_506_507=$($ev506.Count) KernelPower_41_42_107_109=$($ev41.Count)"
$summaryLines += "qcwlan_events=$($evWlan.Count) bt_events=$($btAll.Count)"
$summaryLines += "sleepst_T=$t aosd=$aosd cxsd=$cxsd ddr=$ddr valid=$valid"
$summaryLines += "nvtbb=$nvt fw_wdt_reset=$resets"
$summaryLines += "bcd_debug=$($debugLine -join '; ') bcd_testsigning=$($testLine -join '; ')"
Save-Lines 'summary.txt' $summaryLines

Write-Host ''
Write-Host '=== КРАТКАЯ СВОДКА ==='
$script:Summary | ForEach-Object { Write-Host $_ }
Write-Host "Папка снимка: $OutDir"
Write-Host 'Снимок read-only: система не изменялась.'
exit 0
