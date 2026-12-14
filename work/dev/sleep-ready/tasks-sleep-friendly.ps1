#requires -Version 5.1
<#
.SYNOPSIS
  Проверяет три задачи elish на влияние на сон. По умолчанию НИЧЕГО не меняет.

.DESCRIPTION
  Задачи:
    \elish-gpu-wd       — gpu-watchdog.ps1, AtStartup, 10 мин опрос по 10 с
    \elishaudinst       — C:\elish\adsp\aud_go.cmd
    \elish\WiFiRetry    — wifi-retry.ps1, до 20 попыток

  Скрипт только читает задачи, их триггеры/действия/параметры и печатает:
    что запускают, когда, может ли задача будить/работать от батареи,
    мешает ли она сну и почему.

  НИЧЕГО не удаляется. Единственное допустимое изменение — отключение
  \elish-gpu-wd по явному флагу -DisableGpuWatchdog, и только если нет
  C:\elish\gpu\armed (незавершённый GPU-прогон). Для изменения нужны
  одновременно -Apply и -DisableGpuWatchdog; старое состояние задачи
  пишется в C:\elish\pkg\backup-sleepready\<метка>\state.json.

.PARAMETER Apply
  Применить изменения (сейчас это только отключение gpu-wd по флагу).
  Без -Apply — DRY-RUN.

.PARAMETER DisableGpuWatchdog
  Разрешить отключить задачу \elish-gpu-wd. Работает только при отсутствии
  C:\elish\gpu\armed и только вместе с -Apply (иначе это DRY-RUN).

.PARAMETER Pkg
  Каталог для backup-sleepready и логов. По умолчанию C:\elish\pkg.

.EXAMPLE
  & ([scriptblock]::Create((Get-Content -Raw -Encoding UTF8 C:\elish\pkg\sleep-ready\tasks-sleep-friendly.ps1)))

.EXAMPLE
  & ([scriptblock]::Create((Get-Content -Raw -Encoding UTF8 C:\elish\pkg\sleep-ready\tasks-sleep-friendly.ps1))) -Apply -DisableGpuWatchdog

.NOTES
  Планшет elish, Windows 11 ARM64, Windows PowerShell 5.1, администратор.
  Файл сохранён в UTF-8 с BOM.
#>
[CmdletBinding()]
param(
    [switch]$Apply,
    [string]$Pkg = 'C:\elish\pkg',
    [switch]$DisableGpuWatchdog
)

$ErrorActionPreference = 'Stop'
$tool = 'tasks-sleep-friendly'
$ts = Get-Date -Format 'yyyyMMdd-HHmmss'
$bkRoot = Join-Path $Pkg 'backup-sleepready'
$bk = Join-Path $bkRoot $ts
$statePath = Join-Path $bk 'state.json'
$armedPath = 'C:\elish\gpu\armed'
$script:LogPath = $null
$script:State = $null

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
    if (-not $Apply -or ($null -eq $script:State)) { return }
    if (-not (Test-Path -LiteralPath $bk)) { New-Item -ItemType Directory -Force -Path $bk | Out-Null }
    $script:State | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $statePath -Encoding UTF8
}

function Write-Cache {
    try {
        if (Get-Command -Name Write-VolumeCache -ErrorAction SilentlyContinue) {
            Write-VolumeCache -DriveLetter C -ErrorAction Stop
        }
    } catch { }
}

function Describe-Trigger($Trigger) {
    $type = [string]$Trigger.CimClass.CimClassName
    $type = $type -replace '^MSFT_Task', ''
    $type = $type -replace 'Trigger$', ''
    $parts = @($type)
    if (($Trigger.PSObject.Properties.Name -contains 'StartBoundary') -and $Trigger.StartBoundary) {
        $parts += ("start={0}" -f $Trigger.StartBoundary)
    }
    if (($Trigger.PSObject.Properties.Name -contains 'Repetition') -and $Trigger.Repetition -and $Trigger.Repetition.Interval) {
        $parts += ("repeat={0}" -f $Trigger.Repetition.Interval)
    }
    if (($Trigger.PSObject.Properties.Name -contains 'Enabled') -and (-not $Trigger.Enabled)) {
        $parts += 'trigger-disabled'
    }
    return ($parts -join '; ')
}

function Get-TaskSafe([string]$TaskPath, [string]$TaskName) {
    try {
        return Get-ScheduledTask -TaskPath $TaskPath -TaskName $TaskName -ErrorAction Stop
    } catch {
        return $null
    }
}

$isAdmin = Test-Admin
if (-not $isAdmin) {
    if ($Apply -and $DisableGpuWatchdog) { throw 'для отключения задачи нужен запуск от администратора' }
}

Start-Log
L "start $tool Apply=$Apply DisableGpuWatchdog=$DisableGpuWatchdog Pkg=$Pkg"
L "C:\elish\gpu\armed exists=$([bool](Test-Path -LiteralPath $armedPath))"
if (-not $isAdmin) { L 'WARN: процесс не администратор; часть сведений о задачах может быть недоступна' }

$targets = @(
    [pscustomobject]@{ Path = '\';       Name = 'elish-gpu-wd'; Label = '\elish-gpu-wd';       Kind = 'gpu' },
    [pscustomobject]@{ Path = '\';       Name = 'elishaudinst'; Label = '\elishaudinst';       Kind = 'aud' },
    [pscustomobject]@{ Path = '\elish\'; Name = 'WiFiRetry';    Label = '\elish\WiFiRetry';    Kind = 'wifi' }
)

$issues = 0
$summary = @()
$gpuTask = $null

try {
    foreach ($target in $targets) {
        $t = Get-TaskSafe $target.Path $target.Name
        if ($null -eq $t) {
            $issues++
            L "MISSING $($target.Label): задача не найдена (путь $($target.Path), имя $($target.Name))"
            $summary += [pscustomobject]@{
                Task = $target.Label
                Found = $false
                State = '-'
                WakeToRun = '-'
                OnBattery = '-'
                StopOnBattery = '-'
                TimeLimit = '-'
                Impact = 'задача отсутствует'
            }
            continue
        }
        if ($target.Kind -eq 'gpu') { $gpuTask = $t }

        $info = $null
        try { $info = Get-ScheduledTaskInfo -TaskPath $target.Path -TaskName $target.Name -ErrorAction Stop } catch { }

        $actions = @($t.Actions | ForEach-Object {
            $exe = [string]$_.Execute
            $arg = [string]$_.Arguments
            ("{0} {1}" -f $exe, $arg).Trim()
        }) -join ' | '
        $triggers = @($t.Triggers | ForEach-Object { Describe-Trigger $_ }) -join ' | '
        if (-not $triggers) { $triggers = '(нет)' }

        $impact = @()
        if ($t.Settings.WakeToRun) { $impact += 'WakeToRun=да (может будить систему)' }
        if (-not $t.Settings.DisallowStartIfOnBatteries) { $impact += 'старт от батареи разрешён' }
        if (-not $t.Settings.StopIfGoingOnBatteries) { $impact += 'не остановится при переходе на батарею' }
        if (@($t.Triggers | Where-Object { $_.CimClass.CimClassName -match 'Boot|Logon' }).Count -gt 0) {
            $impact += 'стартует при загрузке/входе'
        }

        switch ($target.Kind) {
            'gpu' {
                $impact += '10 мин опрос каждые 10 с; ставит QCDX Start=4'
                if (Test-Path -LiteralPath $armedPath) {
                    $impact += 'ARMED: может pnputil disable GPU и shutdown /r'
                } else {
                    $impact += 'armed отсутствует'
                }
                $impact += 'вывод: мешает первым 10 мин после загрузки; при armed может перезагрузить'
            }
            'wifi' {
                $impact += 'до 20 попыток × ~95 с; может держать PCIe/Wi-Fi до ~30 мин'
                $impact += 'вывод: мешает, если Wi-Fi не поднялся с первой попытки'
            }
            'aud' {
                $impact += 'aud_go.cmd; содержимое на планшете, может держать ADSP/аудио'
                $impact += 'вывод: потенциально мешает; проверить aud_go.cmd вручную'
            }
        }

        L "TASK $($target.Label)"
        L "  state=$($t.State) author=$($t.Author) runlevel=$($t.Principal.RunLevel) user=$($t.Principal.UserId)"
        L "  actions=$actions"
        L "  triggers=$triggers"
        L ("  settings: WakeToRun={0} DisallowStartIfOnBatteries={1} StopIfGoingOnBatteries={2} ExecutionTimeLimit={3} MultipleInstances={4} StartWhenAvailable={5}" -f `
            $t.Settings.WakeToRun, $t.Settings.DisallowStartIfOnBatteries, $t.Settings.StopIfGoingOnBatteries, `
            $t.Settings.ExecutionTimeLimit, $t.Settings.MultipleInstances, $t.Settings.StartWhenAvailable)
        if ($info) {
            L ("  last={0} result=0x{1:X} next={2}" -f $info.LastRunTime, [int64]$info.LastTaskResult, $info.NextRunTime)
        }
        L ("  impact: " + ($impact -join '; '))

        $summary += [pscustomobject]@{
            Task = $target.Label
            Found = $true
            State = [string]$t.State
            WakeToRun = [bool]$t.Settings.WakeToRun
            OnBattery = (-not [bool]$t.Settings.DisallowStartIfOnBatteries)
            StopOnBattery = [bool]$t.Settings.StopIfGoingOnBatteries
            TimeLimit = [string]$t.Settings.ExecutionTimeLimit
            Impact = ($impact -join '; ')
        }
    }

    $summary | Format-Table -AutoSize -Wrap | Out-String | Write-Host

    # Единственное разрешённое изменение: отключить gpu-wd по флагу и только без armed.
    if ($DisableGpuWatchdog) {
        if ($null -eq $gpuTask) {
            $issues++
            L 'DISABLE-GPU-WD: задача \elish-gpu-wd не найдена — отключать нечего'
        } elseif (Test-Path -LiteralPath $armedPath) {
            $issues++
            L "DISABLE-GPU-WD: ОТКАЗ — существует $armedPath (незавершённый GPU-прогон). Задачу не трогаю."
            if ($Apply) { throw "C:\elish\gpu\armed существует: отключение elish-gpu-wd запрещено" }
        } elseif ([string]$gpuTask.State -eq 'Disabled') {
            L 'DISABLE-GPU-WD: задача уже Disabled — изменение не нужно'
        } else {
            L "DO disable \elish-gpu-wd: state=$($gpuTask.State) -> Disabled"
            if ($Apply) {
                if (Test-Path -LiteralPath $bk) { throw "метка $ts уже существует: $bk" }
                if (-not (Test-Path -LiteralPath $bk)) { New-Item -ItemType Directory -Force -Path $bk | Out-Null }
                $script:State = [ordered]@{
                    tool = $tool
                    version = 1
                    ts = $ts
                    apply = [bool]$Apply
                    computer = $env:COMPUTERNAME
                    changes = @()
                }
                $change = [ordered]@{
                    kind = 'task'
                    taskPath = '\'
                    taskName = 'elish-gpu-wd'
                    wasEnabled = $true
                    nowEnabled = $false
                    action = 'disable'
                    readBackState = $null
                }
                $script:State.changes += $change
                Save-State
                Disable-ScheduledTask -TaskPath '\' -TaskName 'elish-gpu-wd' -ErrorAction Stop | Out-Null
                $after = Get-TaskSafe '\' 'elish-gpu-wd'
                if ($null -eq $after -or [string]$after.State -ne 'Disabled') {
                    throw "read-back \elish-gpu-wd: state=$($after.State), ожидалось Disabled"
                }
                $change.readBackState = [string]$after.State
                Save-State
                L "OK  \elish-gpu-wd: state=$($after.State)"
                Write-Cache
                L "state: $statePath"
            } else {
                L 'DRY would disable \elish-gpu-wd (изменение не сделано)'
            }
        }
    } else {
        L 'изменений нет: отключение \elish-gpu-wd допускается только по -DisableGpuWatchdog (и только без C:\elish\gpu\armed)'
    }

    L 'НИЧЕГО не удалялось: Unregister-ScheduledTask/Remove-Item для задач не вызывались.'
    if ($issues -gt 0) { exit 1 } else { exit 0 }
} catch {
    L "ERROR: $_"
    exit 1
} finally {
    Flush-Log
}
