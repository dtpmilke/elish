<#
.SYNOPSIS
    Замер сна на батарее: точка "КОНЕЦ" и разбор результатов.

.DESCRIPTION
    1. Делает powercfg /sleepstudy /output <каталог>\ss.html (нужны права администратора).
    2. Разбирает JSON внутри ss.html: берёт самую длинную сессию длиннее
       -MinDurationSec секунд, начавшуюся после метки из start.json.
       Печатает длительность, OnAc, ёмкости вход/полная/выход, расход mWh
       и среднюю мощность в Вт (только при OnAc=false).
    3. Разбирает C:\Windows\elishnt.log: строки src=sleeptick в окне замера,
       доли времени engaged=1 / engaged=0, число переходов, значения idx/mask/pdc/ref2.
    4. Дописывает строку в measure-log.csv и сохраняет result.json.

    Ничего в системе не меняет, кроме файлов внутри каталога диагностики.

.PARAMETER Dir
    Каталог замера, созданный measure-start.ps1. Если не задан - берётся
    последний measure-* с start.json в -BaseDir.

.PARAMETER BaseDir
    Каталог диагностики. По умолчанию C:\elish\diag.

.PARAMETER MinDurationSec
    Минимальная длительность сессии сна в секундах (строго больше). По умолчанию 60.

.PARAMETER SsFile
    Готовый ss.html вместо запуска powercfg (для анализа/отладки). Система не опрашивается.

.PARAMETER LogFile
    Путь к elishnt.log. По умолчанию C:\Windows\elishnt.log.

.PARAMETER Change
    Что менялось в этом прогоне (пишется в CSV).

.PARAMETER Comment
    Произвольный комментарий (пишется в CSV).

.PARAMETER NoCsv
    Не дописывать measure-log.csv.

.NOTES
    Единицы: Duration в ss.html - МИКРОсекунды; ёмкости WMI/sleepstudy - mWh.
    Средняя мощность: W = mWh * 3.6 / секунды.
#>
param(
    [string]$Dir = '',
    [string]$BaseDir = 'C:\elish\diag',
    [int]$MinDurationSec = 60,
    [string]$SsFile = '',
    [string]$LogFile = 'C:\Windows\elishnt.log',
    [string]$Change = '',
    [string]$Comment = '',
    [switch]$NoCsv
)

$ErrorActionPreference = 'Continue'
$Inv = [System.Globalization.CultureInfo]::InvariantCulture
$ScriptVersion = '1.0'
$SessionsPattern = '"Type":(?<type>\d+),"SessionId":(?<sid>\d+),[^{}]*?"EntryTimestamp":"(?<entry>[^"]+)","EntryTimestampLocal":"[^"]*","ExitTimestamp":"(?<exit>[^"]+)","ExitTimestampLocal":"[^"]*","Duration":(?<dur>\d+),"OnAc":(?<ac>true|false),[^{}]*?"EntryRemainingCapacity":(?<er>\d+),"EntryFullChargeCapacity":(?<ef>\d+),"ExitRemainingCapacity":(?<xr>\d+)'

function Format-Inv {
    param($Value, [string]$Fmt)
    if ($null -eq $Value) { return '' }
    return $Value.ToString($Fmt, $Inv)
}

function Read-TextFile {
    # StreamReader сам определяет BOM (UTF-8 / UTF-16 LE / UTF-16 BE) и снимает его.
    param([string]$Path)
    $utf8 = [System.Text.UTF8Encoding]::new($false)
    $sr = [System.IO.StreamReader]::new($Path, $utf8, $true)
    try { return $sr.ReadToEnd() }
    finally { $sr.Dispose() }
}

function Parse-Utc {
    param([string]$Text)
    return [DateTime]::Parse($Text, $Inv, [System.Globalization.DateTimeStyles]::AdjustToUniversal -bor [System.Globalization.DateTimeStyles]::AssumeUniversal)
}

function Get-Prop {
    param($Object, [string]$Name, $Default = $null)
    if ($null -eq $Object) { return $Default }
    if ($Object.PSObject.Properties[$Name]) { return $Object.$Name }
    return $Default
}

function Format-Groups {
    # "значение xN" по убыванию частоты
    param($Items, [string]$Field)
    $arr = @($Items)
    if ($arr.Count -eq 0) { return '' }
    $g = $arr | Group-Object -Property $Field |
         Sort-Object -Property @{ Expression = 'Count'; Descending = $true }, @{ Expression = 'Name'; Descending = $false }
    return (($g | ForEach-Object { [string]$_.Name + ' x' + $_.Count }) -join ', ')
}

function Get-LogStats {
    param([string]$Path, [DateTime]$FromUtc, [DateTime]$ToUtc)

    $r = [ordered]@{
        path          = $Path
        exists        = $false
        sizeBytes     = $null
        windowFromUtc = $FromUtc.ToString('o')
        windowToUtc   = $ToUtc.ToString('o')
        windowSec     = 0.0
        totalTicks    = 0
        windowTicks   = 0
        engaged1Lines = 0
        engaged0Lines = 0
        coverageSec   = 0.0
        maxGapSec     = 0.0
        engaged1Sec   = 0.0
        engaged0Sec   = 0.0
        engagedPct    = $null
        transitions   = 0
        transUp       = 0
        transDown     = 0
        idx           = ''
        mask          = ''
        pdc           = ''
        ref2          = ''
        error         = $null
    }

    $span = ($ToUtc - $FromUtc).TotalSeconds
    if ($span -gt 0) { $r.windowSec = $span }

    if (-not (Test-Path -LiteralPath $Path)) {
        $r.error = 'файл не найден'
        return [pscustomobject]$r
    }

    $text = ''
    try {
        $r.exists = $true
        $r.sizeBytes = [long](Get-Item -LiteralPath $Path -ErrorAction Stop).Length
        $text = Read-TextFile -Path $Path
    }
    catch {
        $r.error = 'ошибка чтения: ' + $_.Exception.Message
        return [pscustomobject]$r
    }

    $tickPattern = '^T=(?<t>\S+)\s+idx=(?<idx>-?\d+)\s+mask=(?<mask>0x[0-9A-Fa-f]+)\s+pdc=(?<pdc>-?\d+)\s+engaged=(?<eng>[01])\s+enabled=(?<en>\d+)\s+aoac=(?<aoac>\d+)\s+cnt=(?<cnt>\d+)\s+ref0=(?<ref0>0x[0-9A-Fa-f]+)\s+ref1=(?<ref1>0x[0-9A-Fa-f]+)\s+ref2=(?<ref2>0x[0-9A-Fa-f]+)\s+qpc=(?<qpc>0x[0-9A-Fa-f]+)\s+src=(?<src>\S+)'
    $rx = [regex]::new($tickPattern, [System.Text.RegularExpressions.RegexOptions]::Multiline)

    $ticks = New-Object System.Collections.Generic.List[object]
    foreach ($m in $rx.Matches($text)) {
        if ($m.Groups['src'].Value -ne 'sleeptick') { continue }
        $r.totalTicks++
        try { $t = Parse-Utc $m.Groups['t'].Value }
        catch { continue }
        if ($t -lt $FromUtc -or $t -gt $ToUtc) { continue }
        $ticks.Add([pscustomobject]@{
            Time    = $t
            Idx     = $m.Groups['idx'].Value
            Mask    = $m.Groups['mask'].Value
            Pdc     = $m.Groups['pdc'].Value
            Engaged = [int]$m.Groups['eng'].Value
            Ref2    = $m.Groups['ref2'].Value
        })
    }

    if ($ticks.Count -eq 0) {
        $r.error = 'в окне замера нет строк src=sleeptick'
        return [pscustomobject]$r
    }

    $sorted = @($ticks | Sort-Object -Property Time)
    $r.windowTicks = $sorted.Count
    $r.engaged1Lines = @($sorted | Where-Object { $_.Engaged -eq 1 }).Count
    $r.engaged0Lines = @($sorted | Where-Object { $_.Engaged -eq 0 }).Count

    $e1 = 0.0
    $e0 = 0.0
    $maxGap = 0.0
    for ($i = 0; $i -lt $sorted.Count - 1; $i++) {
        $dt = ($sorted[$i + 1].Time - $sorted[$i].Time).TotalSeconds
        if ($dt -lt 0) { continue }
        if ($dt -gt $maxGap) { $maxGap = $dt }
        if ($sorted[$i].Engaged -eq 1) { $e1 += $dt } else { $e0 += $dt }
    }

    $tr = 0
    $up = 0
    $down = 0
    for ($i = 0; $i -lt $sorted.Count - 1; $i++) {
        if ($sorted[$i].Engaged -ne $sorted[$i + 1].Engaged) {
            $tr++
            if ($sorted[$i + 1].Engaged -eq 1) { $up++ } else { $down++ }
        }
    }

    $r.engaged1Sec = $e1
    $r.engaged0Sec = $e0
    $r.coverageSec = $e1 + $e0
    $r.maxGapSec = $maxGap
    $r.transitions = $tr
    $r.transUp = $up
    $r.transDown = $down
    if (($e1 + $e0) -gt 0) { $r.engagedPct = 100.0 * $e1 / ($e1 + $e0) }

    $r.idx  = Format-Groups -Items $sorted -Field 'Idx'
    $r.mask = Format-Groups -Items $sorted -Field 'Mask'
    $r.pdc  = Format-Groups -Items $sorted -Field 'Pdc'
    $r.ref2 = Format-Groups -Items $sorted -Field 'Ref2'

    return [pscustomobject]$r
}

# ---------------------------------------------------------------- каталог и метка

if ($MinDurationSec -lt 0) { $MinDurationSec = 0 }

if ([string]::IsNullOrWhiteSpace($Dir)) {
    $cands = @()
    if (Test-Path -LiteralPath $BaseDir) {
        $cands = @(Get-ChildItem -LiteralPath $BaseDir -Directory -Filter 'measure-*' -ErrorAction SilentlyContinue |
                   Where-Object { Test-Path -LiteralPath (Join-Path $_.FullName 'start.json') } |
                   Sort-Object -Property Name -Descending)
    }
    if ($cands.Count -eq 0) {
        Write-Host ('[!] Не найден ни один каталог measure-* с start.json в ' + $BaseDir)
        Write-Host '    Укажите каталог явно: measure-end.ps1 -Dir "C:\elish\diag\measure-..."'
        return
    }
    $Dir = $cands[0].FullName
    Write-Host ('Каталог не задан, взят последний: ' + $Dir)
}

if (-not (Test-Path -LiteralPath $Dir)) {
    Write-Host ('[!] Каталог не существует: ' + $Dir)
    return
}
$Dir = (Resolve-Path -LiteralPath $Dir).Path

$startPath = Join-Path $Dir 'start.json'
if (-not (Test-Path -LiteralPath $startPath)) {
    Write-Host ('[!] В каталоге нет start.json: ' + $startPath)
    Write-Host '    Каталог должен быть создан measure-start.ps1.'
    return
}

try {
    $start = Read-TextFile -Path $startPath | ConvertFrom-Json
}
catch {
    Write-Host ('[!] Не удалось разобрать start.json: ' + $_.Exception.Message)
    return
}

$startUtcText = [string](Get-Prop $start 'startUtc' '')
if (-not $startUtcText) {
    Write-Host '[!] В start.json нет поля startUtc'
    return
}
try {
    $startUtc = Parse-Utc $startUtcText
}
catch {
    Write-Host ('[!] Некорректный startUtc в start.json: ' + $startUtcText)
    return
}

$label = [string](Get-Prop $start 'label' (Split-Path -Path $Dir -Leaf))
$startLogSize = $null
if ($start.PSObject.Properties['elishntLog'] -and $start.elishntLog -and $start.elishntLog.PSObject.Properties['sizeBytes']) {
    $startLogSize = $start.elishntLog.sizeBytes
}
$plannedMinutes = Get-Prop $start 'minutesPlanned' $null

$isAdmin = $false
try {
    $id = [Security.Principal.WindowsIdentity]::GetCurrent()
    $pr = New-Object Security.Principal.WindowsPrincipal($id)
    $isAdmin = $pr.IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
}
catch { }

Write-Host '============================================================'
Write-Host ' ЗАМЕР СНА НА БАТАРЕЕ: КОНЕЦ'
Write-Host (' Каталог: ' + $Dir)
Write-Host (' Метка:   ' + $startUtc.ToString('yyyy-MM-dd HH:mm:ss') + 'Z  (' + $startUtc.ToLocalTime().ToString('yyyy-MM-dd HH:mm:ss zzz') + ')')
if ($null -ne $plannedMinutes) { Write-Host (' План:    ' + $plannedMinutes + ' мин') }
Write-Host (' Права:   ' + $(if ($isAdmin) { 'администратор' } else { 'НЕ администратор (powercfg/лог могут быть недоступны)' }))

# ---------------------------------------------------------------- sleepstudy

$ssPath = ''
$ssSource = ''
$ssText = ''
$ssError = $null

if (-not [string]::IsNullOrWhiteSpace($SsFile)) {
    if (-not (Test-Path -LiteralPath $SsFile)) {
        Write-Host ('[!] Файл ss.html не найден: ' + $SsFile)
        return
    }
    $ssPath = (Resolve-Path -LiteralPath $SsFile).Path
    $ssSource = 'file'
    Write-Host (' powercfg пропущен, разбор готового файла: ' + $ssPath)
}
else {
    $ssPath = Join-Path $Dir 'ss.html'
    $ssTmp = Join-Path $Dir 'ss.tmp.html'
    $ssSource = 'powercfg'
    if (Test-Path -LiteralPath $ssTmp) {
        try { Remove-Item -LiteralPath $ssTmp -Force -ErrorAction Stop } catch { }
    }
    Write-Host ' Запуск: powercfg /sleepstudy (ss.html заменится только при успехе) ...'
    $cmdLine = 'powercfg.exe /sleepstudy /output "' + $ssTmp + '" 2>&1'
    $out = (& cmd.exe /c $cmdLine | Out-String)
    $code = $LASTEXITCODE
    if ($code -eq 0 -and (Test-Path -LiteralPath $ssTmp)) {
        try {
            Move-Item -LiteralPath $ssTmp -Destination $ssPath -Force -ErrorAction Stop
        }
        catch {
            $ssError = 'не удалось заменить ss.html: ' + $_.Exception.Message
        }
    }
    else {
        $ssError = 'powercfg завершился с кодом ' + $code + ': ' + $out.Trim()
    }
    if (Test-Path -LiteralPath $ssTmp) {
        try { Remove-Item -LiteralPath $ssTmp -Force -ErrorAction Stop } catch { }
    }
    if ($ssError) {
        Write-Host (' [!] ' + $ssError)
        Write-Host '     Нужны права администратора и поддержка sleepstudy системой.'
        Write-Host '     Старый ss.html (если был) не изменён.'
    }
}

$sessions = New-Object System.Collections.Generic.List[object]
$parseErrors = 0
$ssBytes = $null

if ($ssError -eq $null) {
    try {
        $ssBytes = [long](Get-Item -LiteralPath $ssPath -ErrorAction Stop).Length
        $ssText = Read-TextFile -Path $ssPath
    }
    catch {
        $ssError = 'ошибка чтения ss.html: ' + $_.Exception.Message
        Write-Host (' [!] ' + $ssError)
    }
}

if ($ssError -eq $null) {
    foreach ($m in [regex]::Matches($ssText, $SessionsPattern)) {
        try {
            $entry = Parse-Utc $m.Groups['entry'].Value
            $exit = Parse-Utc $m.Groups['exit'].Value
            $durSec = [double]$m.Groups['dur'].Value / 1000000.0
            $sessions.Add([pscustomobject]@{
                Type         = [int]$m.Groups['type'].Value
                SessionId    = [int]$m.Groups['sid'].Value
                EntryUtc     = $entry
                ExitUtc      = $exit
                DurationSec  = $durSec
                OnAc         = ($m.Groups['ac'].Value -eq 'true')
                EntryMWh     = [long]$m.Groups['er'].Value
                FullMWh      = [long]$m.Groups['ef'].Value
                ExitMWh      = [long]$m.Groups['xr'].Value
                EntryRaw     = $m.Groups['entry'].Value
                ExitRaw      = $m.Groups['exit'].Value
            })
        }
        catch {
            $parseErrors++
        }
    }
}

$after = @()
$candidates = @()
$best = $null
if ($ssError -eq $null) {
    Write-Host (' ss.html: ' + (Format-Inv $ssBytes '#,0') + ' байт; сессий в отчёте: ' + $sessions.Count + $(if ($parseErrors -gt 0) { '; ошибок разбора: ' + $parseErrors } else { '' }))
    if ($sessions.Count -eq 0) {
        Write-Host ' [!] Ни одной сессии не найдено. Возможно, изменился формат ss.html.'
    }

    $after = @($sessions | Where-Object { $_.EntryUtc -ge $startUtc } | Sort-Object -Property DurationSec -Descending)
    $candidates = @($after | Where-Object { $_.DurationSec -gt $MinDurationSec })
    if ($candidates.Count -gt 0) { $best = $candidates[0] }

    Write-Host (' после метки: ' + $after.Count + '; длиннее ' + $MinDurationSec + ' c: ' + $candidates.Count)

    if ($null -eq $best) {
        Write-Host ' [!] Нет подходящей сессии: сон не состоялся, метка неверна или формат другой.'
        if ($after.Count -gt 0) {
            Write-Host '     Самые длинные после метки (для диагностики):'
            foreach ($s in @($after | Select-Object -First 3)) {
                Write-Host ('       Type=' + $s.Type + ' SessionId=' + $s.SessionId + ' dur=' + (Format-Inv $s.DurationSec '0.0') + ' c entry=' + $s.EntryRaw + ' OnAc=' + $s.OnAc)
            }
        }
    }
    else {
        Write-Host ''
        Write-Host ' ВЫБРАННАЯ СЕССИЯ'
        Write-Host ('   Type=' + $best.Type + ' SessionId=' + $best.SessionId)
        if ($best.Type -ne 2) {
            Write-Host ('   [!] Type=' + $best.Type + ' - не Sleep (2) по SESSION_TYPE_NAMES из ss.html; проверьте, что это нужная сессия.')
        }
        Write-Host ('   вход:  ' + $best.EntryRaw + '   выход: ' + $best.ExitRaw)
        Write-Host ('   длительность: ' + (Format-Inv $best.DurationSec '0.0') + ' c (' + (Format-Inv ($best.DurationSec / 60.0) '0.0') + ' мин)')
        Write-Host ('   OnAc: ' + $best.OnAc)
        Write-Host ('   ёмкость вход/полная/выход: ' + $best.EntryMWh + ' / ' + $best.FullMWh + ' / ' + $best.ExitMWh + ' mWh')

        if ($best.FullMWh -gt 0) {
            Write-Host ('   заряд на входе: ' + (Format-Inv (100.0 * $best.EntryMWh / $best.FullMWh) '0.0') + '%, на выходе: ' + (Format-Inv (100.0 * $best.ExitMWh / $best.FullMWh) '0.0') + '%')
        }

        if ($candidates.Count -gt 1) {
            Write-Host '   Другие кандидаты:'
            foreach ($s in @($candidates | Select-Object -Skip 1 -First 4)) {
                Write-Host ('     dur=' + (Format-Inv $s.DurationSec '0.0') + ' c, Type=' + $s.Type + ', OnAc=' + $s.OnAc + ', entry=' + $s.EntryRaw)
            }
        }
    }
}

if ($null -ne $best) {
    $usedMWh = [long]($best.EntryMWh - $best.ExitMWh)
    $avgW = $null
    if (-not $best.OnAc) {
        if ($usedMWh -gt 0 -and $best.DurationSec -gt 0) {
            $avgW = $usedMWh * 3.6 / $best.DurationSec
        }
    }
    if ($null -ne $avgW) {
        Write-Host ''
        Write-Host (' РАСХОД: ' + $usedMWh + ' mWh (' + (Format-Inv ($usedMWh / 1000.0) '0.000') + ' Wh) за ' + (Format-Inv ($best.DurationSec / 3600.0) '0.000') + ' ч')
        Write-Host (' СРЕДНЯЯ МОЩНОСТЬ: ' + (Format-Inv $avgW '0.000') + ' W')
    }
    elseif ($best.OnAc) {
        Write-Host ''
        Write-Host ' РАСХОД/МОЩНОСТЬ: н/д (OnAc=true, питание от сети)'
    }
    else {
        Write-Host ''
        Write-Host (' РАСХОД/МОЩНОСТЬ: н/д (некорректные ёмкости: ' + $best.EntryMWh + ' -> ' + $best.ExitMWh + ' mWh)')
    }
}

# ---------------------------------------------------------------- elishnt.log

$windowEnd = [DateTime]::UtcNow
if ($null -ne $best) {
    if ($best.ExitUtc -ge $best.EntryUtc) { $windowEnd = $best.ExitUtc }
    else { $windowEnd = $best.EntryUtc.AddSeconds($best.DurationSec) }
}

$log = Get-LogStats -Path $LogFile -FromUtc $startUtc -ToUtc $windowEnd

Write-Host ''
Write-Host ' ELISHNT.LOG'
if (-not $log.exists) {
    Write-Host ('   ' + $LogFile + ': ' + $log.error)
}
else {
    $logSizeText = Format-Inv $log.sizeBytes '#,0'
    $wasText = 'н/д'
    if ($null -ne $startLogSize) { $wasText = (Format-Inv ([long]$startLogSize) '#,0') + ' байт' }
    Write-Host ('   ' + $LogFile + ': ' + $logSizeText + ' байт (на старте: ' + $wasText + ')')

    if ($log.error) {
        Write-Host ('   ' + $log.error)
    }
    else {
        $covPct = 0.0
        if ($log.windowSec -gt 0) { $covPct = 100.0 * $log.coverageSec / $log.windowSec }
        Write-Host ('   окно ' + (Format-Inv $log.windowSec '0.0') + ' c; sleeptick в окне: ' + $log.windowTicks + ' из ' + $log.totalTicks + '; покрытие ' + (Format-Inv $log.coverageSec '0.0') + ' c (' + (Format-Inv $covPct '0.0') + '%), макс. интервал ' + (Format-Inv $log.maxGapSec '0.0') + ' c')
        if ($null -ne $log.engagedPct) {
            Write-Host ('   engaged=1: ' + (Format-Inv $log.engagedPct '0.0') + '% (' + (Format-Inv $log.engaged1Sec '0.0') + ' c, строк ' + $log.engaged1Lines + '); engaged=0: ' + (Format-Inv (100.0 - $log.engagedPct) '0.0') + '% (' + (Format-Inv $log.engaged0Sec '0.0') + ' c, строк ' + $log.engaged0Lines + ')')
        }
        else {
            Write-Host '   engaged: н/д (меньше двух строк sleeptick, нечего взвешивать)'
        }
        Write-Host ('   переходы: ' + $log.transitions + ' (0->1: ' + $log.transUp + ', 1->0: ' + $log.transDown + ')')
        Write-Host ('   idx:  ' + $log.idx)
        Write-Host ('   mask: ' + $log.mask)
        Write-Host ('   pdc:  ' + $log.pdc)
        Write-Host ('   ref2: ' + $log.ref2)
    }
}

# ---------------------------------------------------------------- итог, CSV, result.json

$wText = 'n/a'
if ($null -ne $best -and -not $best.OnAc -and ($best.EntryMWh - $best.ExitMWh) -gt 0 -and $best.DurationSec -gt 0) {
    $wText = Format-Inv (($best.EntryMWh - $best.ExitMWh) * 3.6 / $best.DurationSec) '0.000'
}
$engText = 'n/a'
if ($null -ne $log.engagedPct) { $engText = Format-Inv $log.engagedPct '0.0' }

if ($null -ne $best) {
    Write-Host ''
    Write-Host ('INFO dur_s=' + (Format-Inv $best.DurationSec '0.0') + ' type=' + $best.Type + ' session=' + $best.SessionId + ' used_mWh=' + ($best.EntryMWh - $best.ExitMWh) + ' change="' + $Change + '"')
}

$usedOut = $null
$avgWOut = $null
if ($null -ne $best) {
    $usedOut = [long]($best.EntryMWh - $best.ExitMWh)
    if ($wText -ne 'n/a') { $avgWOut = [double]::Parse($wText, $Inv) }
}

$selOut = $null
if ($null -ne $best) {
    $selOut = [ordered]@{
        type                = $best.Type
        sessionId           = $best.SessionId
        entryUtc            = $best.EntryUtc.ToString('o')
        exitUtc             = $best.ExitUtc.ToString('o')
        durationSec         = [math]::Round($best.DurationSec, 3)
        onAc                = $best.OnAc
        entryRemaining_mWh  = $best.EntryMWh
        entryFullCharge_mWh = $best.FullMWh
        exitRemaining_mWh   = $best.ExitMWh
        used_mWh            = $usedOut
        avg_W               = $avgWOut
        entryTimestampRaw   = $best.EntryRaw
        exitTimestampRaw    = $best.ExitRaw
    }
}

$csvPath = Join-Path $BaseDir 'measure-log.csv'

$trCsv = ''
if (-not $log.error) { $trCsv = $log.transitions }

$statusCsv = 'ok'
if ($ssError) { $statusCsv = 'ss_error' }
elseif ($null -eq $best) { $statusCsv = 'no_session' }

if (-not $NoCsv) {
    $row = [pscustomobject][ordered]@{
        timestamp   = [DateTimeOffset]::Now.ToString('o')
        label       = $label
        status      = $statusCsv
        dir         = $Dir
        duration_s  = $(if ($null -ne $best) { Format-Inv $best.DurationSec '0.0' } else { '' })
        on_ac       = $(if ($null -ne $best) { $best.OnAc.ToString().ToLowerInvariant() } else { '' })
        entry_mWh   = $(if ($null -ne $best) { $best.EntryMWh } else { '' })
        full_mWh    = $(if ($null -ne $best) { $best.FullMWh } else { '' })
        exit_mWh    = $(if ($null -ne $best) { $best.ExitMWh } else { '' })
        used_mWh    = $(if ($null -ne $best) { $usedOut } else { '' })
        avg_W       = $(if ($null -ne $best) { $wText } else { '' })
        engaged_pct = $engText
        transitions = $trCsv
        type        = $(if ($null -ne $best) { $best.Type } else { '' })
        session_id  = $(if ($null -ne $best) { $best.SessionId } else { '' })
        change      = $Change
        comment     = $Comment
    }
    try {
        $row | Export-Csv -LiteralPath $csvPath -Append -NoTypeInformation -Encoding UTF8 -Delimiter ';'
        Write-Host ('CSV: добавлена строка в ' + $csvPath)
    }
    catch {
        Write-Host ('[!] Не удалось дописать CSV ' + $csvPath + ': ' + $_.Exception.Message)
    }
}

$resultObj = [ordered]@{
    schema          = 1
    scriptVersion   = $ScriptVersion
    measuredAtUtc   = [DateTime]::UtcNow.ToString('o')
    status          = $statusCsv
    dir             = $Dir
    label           = $label
    startUtc        = $startUtc.ToString('o')
    minDurationSec  = $MinDurationSec
    isAdmin         = $isAdmin
    ssFile          = $ssPath
    ssSource        = $ssSource
    ssSizeBytes     = $ssBytes
    ssError         = $ssError
    sessionsTotal   = $sessions.Count
    sessionsAfter   = $after.Count
    sessionsOverMin = $candidates.Count
    selected        = $selOut
    power           = [ordered]@{
        used_mWh = $usedOut
        avg_W    = $avgWOut
        onAc     = $(if ($null -ne $best) { $best.OnAc } else { $null })
    }
    log             = $log
    change          = $Change
    comment         = $Comment
    resultLine      = 'RESULT W=' + $wText + ' engaged%=' + $engText
}

try {
    $resultJson = $resultObj | ConvertTo-Json -Depth 8
    [System.IO.File]::WriteAllText((Join-Path $Dir 'result.json'), $resultJson + "`r`n", [System.Text.UTF8Encoding]::new($true))
}
catch {
    Write-Host ('[!] Не удалось записать result.json: ' + $_.Exception.Message)
}

Write-Host ('RESULT W=' + $wText + ' engaged%=' + $engText)
