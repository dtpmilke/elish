param([switch]$Interactive,[switch]$Direct,[switch]$D3D12)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
if ($Direct -and $D3D12) { throw 'Choose one test' }
$task = if ($Direct) { 'elish-p2j-direct-readback' } elseif ($D3D12) { 'elish-p2j-dgvoodoo-d3d12-r3' } else { 'elish-p2j-readback-ab' }
$root = "C:\Games\$task"
$driverHash = '30D72E11DC727BF30CD55786F6908720338BCEA988383E924CEE0F9B446F26B6'
$wrapperHash = '060CB161EB7A0C608A520185F0B334DB325AD71D69016BC26060C9D5B9651F7D'
$wrapper = 'C:\Games\dgVoodoo2\MS\x86\D3D9.dll'
$exe = if ($Direct) { 'direct.exe' } elseif ($D3D12) { 'probe-capture.exe' } else { 'probe.exe' }
$probeHash = switch ($exe) {
    'direct.exe' { '4E652935B0AE9A3FF923A71163AB212F8F313B82029B4E17CD1FB8C0CEBEC92F' }
    'probe-capture.exe' { 'CFB769E0005B788AF8439A4D8BD06C225597285A4B42E2A1D7C98B67F7EEE337' }
    default { 'C75FF73CA727F7FF7297BC09F6A5EC3793524133863E2EEAF5CEFBEE53964C0F' }
}
$confHashes = @{
    fl11 = '0E2A62C03EF4A960DA25D5B44535065DCFADD2B5ECA2C014F1F3128A891FD2A2'
    warp = '31A0B6DC98C8853ACEEC602A3BE3F7DED8DD39649ACA8F97FAA44D0555B33D36'
    d3d12 = 'D14C11E6AB2C13DCE3BD423FC2DBCD754F2C11C92F282BED188973DB446BB5FC'
}
$modes = if ($D3D12) { 'd3d12' } else { 'fl11','warp' }
function Assert-Hash($path,$hash) {
    $actual = (Get-FileHash -LiteralPath $path).Hash
    if ($actual -ne $hash) { throw "Hash mismatch: $path $actual" }
    "$actual $path"
}
function Assert-Host {
    if ($env:COMPUTERNAME -ne 'REDACTED' -or $env:USERNAME -ne 'user') { throw 'Unexpected target' }
    $os = Get-CimInstance Win32_OperatingSystem
    $ubr = (Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion' -Name UBR).UBR
    if ($os.BuildNumber -ne '26100' -or $ubr -ne 4349) { throw "Unexpected OS $($os.BuildNumber).$ubr" }
    if (Get-Process -Name FlatOut2 -ErrorAction SilentlyContinue) { throw 'Game already running' }
    $qcdx = Get-CimInstance Win32_SystemDriver -Filter "Name='QCDX'"
    if ($qcdx.State -ne 'Running') { throw 'QCDX not running' }
    $path = $qcdx.PathName.Trim('"') -replace '^\\SystemRoot', $env:SystemRoot -replace '^\\\?\?\\',''
    if ($path -match '^System32\\') { $path = Join-Path $env:SystemRoot $path }
    "OS=$($os.BuildNumber).$ubr QCDX=$($qcdx.State)"
    Assert-Hash $path $driverHash
}
if (!$Interactive) {
    Assert-Host
    if (Get-ScheduledTask -TaskName $task -ErrorAction SilentlyContinue) { throw 'Task already exists' }
    if (Test-Path "$root\run.log") { throw 'Results already exist' }
    $principal = New-ScheduledTaskPrincipal -UserId 'user' -LogonType Interactive -RunLevel Limited
    $actionArgs = "-NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File $root\run-ab.ps1 -Interactive"
    if ($Direct) { $actionArgs += ' -Direct' }
    if ($D3D12) { $actionArgs += ' -D3D12' }
    $action = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument $actionArgs
    $settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Minutes 2)
    Register-ScheduledTask -TaskName $task -Action $action -Principal $principal -Settings $settings | Out-Null
    try {
        Start-ScheduledTask -TaskName $task
        $until = (Get-Date).AddSeconds(105)
        while (!(Test-Path "$root\complete.txt") -and (Get-Date) -lt $until) { Start-Sleep -Milliseconds 500 }
        if (!(Test-Path "$root\complete.txt")) { throw 'Dispatcher deadline' }
        Get-Content "$root\run.log"
        Get-Content "$root\complete.txt"
    } finally {
        if ((Get-ScheduledTask -TaskName $task).State -eq 'Running') { Stop-ScheduledTask -TaskName $task }
        Unregister-ScheduledTask -TaskName $task -Confirm:$false
    }
    return
}
function Note([string]$message) { "$(Get-Date -Format o) $message" | Add-Content "$root\run.log" }
$result = 'INCOMPLETE'
try {
    $session = (Get-Process -Id $PID).SessionId
    $console = @(quser.exe | Where-Object { $_ -match "\bconsole\s+$session\s+" })
    if ($session -eq 0 -or $console.Count -ne 1) { throw "Not the physical console: $session" }
    Note "SESSION=$session $console"
    Assert-Host | ForEach-Object { Note $_ }
    Assert-Hash "$root\$exe" $probeHash | ForEach-Object { Note $_ }
    if ($Direct) {
        if (Test-Path "$root\d3d9.dll") { throw 'Unexpected local D3D9 wrapper' }
    } else {
        Assert-Hash $wrapper $wrapperHash | ForEach-Object { Note $_ }
        foreach ($mode in $modes) {
            Assert-Hash "$root\$mode.conf" $confHashes[$mode] | ForEach-Object { Note $_ }
        }
        $hw = Get-Content -LiteralPath "$root\fl11.conf" -Raw
        $sw = Get-Content -LiteralPath "$root\warp.conf" -Raw
        $rx = [regex]'(?m)^(OutputAPI[ \t]*=[ \t]*)d3d11_fl11_0(?=\r?$)'
        if ($rx.Matches($hw).Count -ne 1 -or $rx.Replace($hw,'${1}d3d11warp') -cne $sw) { throw 'Unexpected config diff' }
        if ($D3D12) {
            $d12 = Get-Content -LiteralPath "$root\d3d12.conf" -Raw
            if ($rx.Replace($hw,'${1}d3d12_fl11_0') -cne $d12) { throw 'Unexpected D3D12 config diff' }
        }
        Copy-Item -LiteralPath $wrapper -Destination "$root\d3d9.dll"
    }
    foreach ($mode in $modes) {
        if (!$Direct) {
            Copy-Item -LiteralPath "$root\$mode.conf" -Destination "$root\dgVoodoo.conf" -Force
            Assert-Hash "$root\dgVoodoo.conf" $confHashes[$mode] | ForEach-Object { Note $_ }
        }
        $since = Get-Date
        $runArgs = @{}
        if ($Direct) { $runArgs.ArgumentList = $mode }
        $style = if ($D3D12) { 'Normal' } else { 'Hidden' }
        $p = Start-Process -FilePath "$root\$exe" -WorkingDirectory $root -WindowStyle $style -PassThru @runArgs `
            -RedirectStandardOutput "$root\$mode.stdout" -RedirectStandardError "$root\$mode.stderr"
        $capture = $null
        try {
            $null = $p.Handle
            Note "$mode PID=$($p.Id)"
            $timeoutLabel = '22s'
            $finished = if ($D3D12) {
                $watch = [Diagnostics.Stopwatch]::StartNew()
                $phase = 'INIT_AND_DRAW'
                $deadline = 45000
                $timeoutLabel = 'TOTAL_90s'
                while (!$p.HasExited -and $watch.ElapsedMilliseconds -lt 90000) {
                    try {
                        $lines = @(Get-Content -LiteralPath "$root\$mode.stdout" -ErrorAction Stop)
                    } catch [IO.IOException] { $lines = @() }
                    if ($phase -ne 'OUTPUT_AND_EXIT' -and ($lines -match '^END LockRect RESULT=')) {
                        $phase = 'OUTPUT_AND_EXIT'; $deadline = $watch.ElapsedMilliseconds + 22000
                        Note "$mode PHASE=$phase ELAPSED_MS=$($watch.ElapsedMilliseconds) BUDGET_MS=22000"
                    } elseif ($phase -eq 'INIT_AND_DRAW' -and ($lines -contains 'BEGIN LockRect')) {
                        $phase = 'LOCK_RECT'; $deadline = $watch.ElapsedMilliseconds + 20000
                        Note "$mode PHASE=$phase ELAPSED_MS=$($watch.ElapsedMilliseconds) BUDGET_MS=20000"
                    }
                    if (!$capture -and $lines -contains 'CAPTURE_READY') {
                        $hwndLine = @($lines -match '^HWND=0x[0-9A-F]{8}$')
                        if ($hwndLine.Count -eq 1) {
                            $handleValue = $hwndLine[0].Substring(7)
                            $capture = Start-Process -FilePath 'powershell.exe' -WindowStyle Hidden -PassThru `
                                -ArgumentList "-NoProfile -ExecutionPolicy Bypass -File $root\capture-probe.ps1 -ProbePid $($p.Id) -WindowHex $handleValue" `
                                -RedirectStandardOutput "$root\screen.stdout" -RedirectStandardError "$root\screen.stderr"
                            $null = $capture.Handle
                            Note "CAPTURE_PID=$($capture.Id) HWND=$handleValue"
                        }
                    }
                    if ($watch.ElapsedMilliseconds -ge $deadline) { $timeoutLabel = $phase; break }
                    if ($p.WaitForExit(150)) { break }
                }
                $p.HasExited
            } else { $p.WaitForExit(22000) }
            if ($finished) { Note "$mode EXIT=$($p.ExitCode)" }
            else { Note "$mode WATCHDOG=$timeoutLabel"; $p.Kill(); $p.WaitForExit() }
        } finally {
            if (!$p.HasExited) { $p.Kill(); $p.WaitForExit() }
            $p.Dispose()
            if ($capture) {
                if (!$capture.WaitForExit(2000)) { Note 'CAPTURE_WATCHDOG'; $capture.Kill(); $capture.WaitForExit() }
                else { Note "CAPTURE_EXIT=$($capture.ExitCode)" }
                $capture.Dispose()
            }
        }
        $events = @(Get-WinEvent -FilterHashtable @{LogName='System'; StartTime=$since} -ErrorAction SilentlyContinue |
            Where-Object { $_.Id -eq 4101 -or $_.ProviderName -match 'DxgKrnl|WHEA|BugCheck' })
        foreach ($e in $events) { Note "SYSTEM_EVENT $($e.TimeCreated) $($e.ProviderName) $($e.Id)" }
        if ($events.Count -or (Select-String -Quiet -Path "$root\$mode.stdout" -Pattern '(?:RESULT|HR|REMOVED_REASON)=0x(887A000[567]|88760870)')) {
            throw 'Stop: possible GPU/system error'
        }
    }
    $result = if ($D3D12) { 'D3D12_COLLECTED' } else { 'PAIR_COLLECTED' }
} catch {
    Note "STOP $_"
} finally {
    if (!$Direct) {
        foreach ($name in 'd3d9.dll','dgVoodoo.conf') {
            if (Test-Path -LiteralPath "$root\$name") { Remove-Item -LiteralPath "$root\$name" }
        }
    }
    $result | Set-Content -LiteralPath "$root\complete.txt" -Encoding ascii
}
