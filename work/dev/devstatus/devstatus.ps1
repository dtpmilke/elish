<#
.SYNOPSIS
    Read-only status probe for the elish tablet debug setup (devstatus v1).

.DESCRIPTION
    Produces a one-line JSON report followed by a short human summary.
    Reported states: ANDROID, FASTBOOT, WINDOWS_UP, WINDOWS_UP_UNDER_KD,
    KD_STOPPED, KD_BUGCHECK, REBOOTING_OR_UNKNOWN, ABSENT.

    Read-only guarantee: this script only spawns "adb devices",
    "fastboot devices", "ping -n 1 -w 1500 <ip>", "arp -a" and one
    ssh "echo ok" probe, it reads files under -KdDir, and it uses
    Test-Path and Get-Process. It never writes files, never starts or
    stops services, never sends kernel debugger input, never reboots.
    Starting the adb server implicitly through "adb devices" is an
    accepted benign side effect.

.PARAMETER KdDir
    Kernel debugger working directory (default C:\kd).

.PARAMETER TabletIp
    Default tablet Windows IP address (default 192.0.2.1).

.PARAMETER TabletMac
    Tablet Wi-Fi MAC used for ARP matching (default 02:00:00:00:00:00).

.PARAMETER AdbSerial
    Expected adb serial (default ELISH_SERIAL).

.PARAMETER SshUser
    SSH user name on the tablet (default user).

.PARAMETER SshHostAlias
    SSH HostKeyAlias used with the pinned known_hosts file.

.PARAMETER SshKeyPath
    SSH private key path (never read by this script, only passed to ssh).

.PARAMETER SshKnownHostsPath
    Pinned known_hosts path (only Test-Path, only passed to ssh).

.PARAMETER KdFreshSeconds
    An out.log is "fresh" when its age is less than or equal to this
    many seconds (default 900).

.PARAMETER AdbPath
    Optional explicit adb.exe path. Empty means auto-resolve from PATH.

.PARAMETER FastbootPath
    Optional explicit fastboot.exe path. Empty means auto-resolve.

.PARAMETER SshPath
    Optional explicit ssh.exe path. Empty means auto-resolve: Windows
    OpenSSH first, then PATH.

.PARAMETER AsJson
    Print only the JSON line, no human summary.

.EXAMPLE
    powershell -NoProfile -ExecutionPolicy Bypass -File .\devstatus.ps1

.EXAMPLE
    powershell -NoProfile -ExecutionPolicy Bypass -File .\devstatus.ps1 -AsJson

.EXAMPLE
    . .\devstatus.ps1
    Get-DevStatusState -Evidence $evidence -KdFreshSeconds 900

.NOTES
    Dot-sourcing the file does not run the probe; all functions are
    available for unit tests. Setting environment variable
    DEVSTATUS_NO_MAIN=1 also suppresses the main body.
#>
param(
    [string]$KdDir = 'C:\kd',
    [string]$TabletIp = '192.0.2.1',
    [string]$TabletMac = '02:00:00:00:00:00',
    [string]$AdbSerial = 'ELISH_SERIAL',
    [string]$SshUser = 'user',
    [string]$SshHostAlias = '192.0.2.1',
    [string]$SshKeyPath = 'C:\elish-pc\secrets\elish_ed25519',
    [string]$SshKnownHostsPath = 'C:\elish-pc\secrets\known_hosts.elish',
    [int]$KdFreshSeconds = 900,
    [string]$AdbPath = '',
    [string]$FastbootPath = '',
    [string]$SshPath = '',
    [switch]$AsJson
)

# ---------------------------------------------------------------------------
# Small pure helpers
# ---------------------------------------------------------------------------

function ConvertTo-AsciiText {
    param(
        [string]$Text = '',
        [int]$MaxChars = 400
    )
    if ($null -eq $Text) { return '' }
    $value = [string]$Text
    $value = $value -replace "`r", ' '
    $value = $value -replace "`n", ' '
    $value = $value -replace "`t", ' '
    $value = [regex]::Replace($value, '[^\x20-\x7E]', '?')
    $value = [regex]::Replace($value, ' {2,}', ' ')
    $value = $value.Trim()
    if ($MaxChars -lt 1) { $MaxChars = 1 }
    if ($value.Length -gt $MaxChars) {
        $value = $value.Substring(0, $MaxChars) + '...'
    }
    return $value
}

function ConvertTo-NormalizedMac {
    param([string]$Mac = '')
    if ([string]::IsNullOrWhiteSpace($Mac)) { return '' }
    $value = $Mac.Trim().ToUpperInvariant()
    $value = $value -replace ':', '-'
    return $value
}

function Resolve-ToolPath {
    param(
        [string]$Explicit = '',
        [string]$Name = '',
        [string[]]$Preferred = @()
    )
    if (-not [string]::IsNullOrWhiteSpace($Explicit)) {
        if (Test-Path -LiteralPath $Explicit) { return $Explicit }
        return ''
    }
    if ($null -ne $Preferred) {
        foreach ($candidate in $Preferred) {
            if ([string]::IsNullOrWhiteSpace($candidate)) { continue }
            if (Test-Path -LiteralPath $candidate) { return $candidate }
        }
    }
    if (-not [string]::IsNullOrWhiteSpace($Name)) {
        $cmd = Get-Command -Name $Name -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($null -ne $cmd) {
            $source = [string]$cmd.Source
            if (-not [string]::IsNullOrWhiteSpace($source)) { return $source }
        }
    }
    return ''
}

# ---------------------------------------------------------------------------
# Hard-timeout, output-safe native command runner
# ---------------------------------------------------------------------------

function Invoke-ReadonlyCommand {
    param(
        [string]$FilePath = '',
        [string]$Arguments = '',
        [int]$TimeoutMs = 3000
    )
    if ($TimeoutMs -gt 3000) { $TimeoutMs = 3000 }
    if ($TimeoutMs -lt 100) { $TimeoutMs = 100 }

    $sw = [System.Diagnostics.Stopwatch]::StartNew()
    $result = [pscustomobject]@{
        exit_code = -1
        timed_out = $false
        ms = 0
        stdout = ''
        stderr = ''
        raw_stdout = ''
        raw_stderr = ''
    }

    if ([string]::IsNullOrWhiteSpace($FilePath) -or (-not (Test-Path -LiteralPath $FilePath))) {
        $result.stderr = 'tool not found'
        $sw.Stop()
        $result.ms = [int]$sw.ElapsedMilliseconds
        return $result
    }

    $proc = $null
    try {
        $psi = New-Object System.Diagnostics.ProcessStartInfo
        $psi.FileName = $FilePath
        $psi.Arguments = $Arguments
        $psi.UseShellExecute = $false
        $psi.CreateNoWindow = $true
        $psi.RedirectStandardOutput = $true
        $psi.RedirectStandardError = $true
        $sysRoot = $env:SystemRoot
        if ([string]::IsNullOrWhiteSpace($sysRoot)) { $sysRoot = 'C:\Windows' }
        $psi.WorkingDirectory = $sysRoot
        $proc = New-Object System.Diagnostics.Process
        $proc.StartInfo = $psi
        [void]$proc.Start()
        $outTask = $proc.StandardOutput.ReadToEndAsync()
        $errTask = $proc.StandardError.ReadToEndAsync()
        $exited = $proc.WaitForExit($TimeoutMs)
        if (-not $exited) {
            $result.timed_out = $true
            try { $proc.Kill() } catch { }
            try { [void]$proc.WaitForExit(500) } catch { }
        }
        $outText = ''
        $errText = ''
        try { if ($outTask.Wait(500)) { $outText = [string]$outTask.Result } } catch { }
        try { if ($errTask.Wait(500)) { $errText = [string]$errTask.Result } } catch { }
        $result.raw_stdout = $outText
        $result.raw_stderr = $errText
        $result.stdout = ConvertTo-AsciiText -Text $outText -MaxChars 400
        $result.stderr = ConvertTo-AsciiText -Text $errText -MaxChars 400
        if ($exited) {
            try { $result.exit_code = [int]$proc.ExitCode } catch { $result.exit_code = -1 }
        } else {
            $result.exit_code = -1
        }
    } catch {
        $result.exit_code = -1
        $result.stderr = ConvertTo-AsciiText -Text ('exception: ' + $_.Exception.Message) -MaxChars 400
    } finally {
        if ($null -ne $proc) { try { $proc.Dispose() } catch { } }
        $sw.Stop()
        $result.ms = [int]$sw.ElapsedMilliseconds
    }
    return $result
}

# ---------------------------------------------------------------------------
# Android / fastboot evidence
# ---------------------------------------------------------------------------

function Get-AdbEvidence {
    param(
        [string]$AdbPath = '',
        [string]$Serial = '',
        [int]$TimeoutMs = 3000
    )
    $res = [pscustomobject]@{
        available = $false
        state = 'unavailable'
        serial = $Serial
        detail = 'adb tool not found'
    }
    if ([string]::IsNullOrWhiteSpace($AdbPath)) { return $res }
    $res.available = $true
    $run = Invoke-ReadonlyCommand -FilePath $AdbPath -Arguments 'devices' -TimeoutMs $TimeoutMs
    if ($run.timed_out) {
        $res.state = 'timeout'
        $res.detail = 'adb devices timed out'
        return $res
    }
    if ($run.exit_code -ne 0) {
        $res.state = 'error'
        $res.detail = 'adb devices exit ' + [string]$run.exit_code
        if (-not [string]::IsNullOrWhiteSpace($run.stderr)) { $res.detail = $res.detail + ': ' + $run.stderr }
        return $res
    }
    $state = 'absent'
    $detail = 'serial not listed'
    $inList = $false
    $knownStates = @('device', 'recovery', 'unauthorized', 'offline', 'sideload')
    foreach ($rawLine in @($run.raw_stdout -split "`n")) {
        $line = ([string]$rawLine).Trim()
        if (-not $inList) {
            if ($line -match 'List of devices attached') { $inList = $true }
            continue
        }
        if ($line.Length -eq 0) { continue }
        $parts = [regex]::Split($line, '\s+')
        if ($parts.Count -lt 1) { continue }
        $lineSerial = [string]$parts[0]
        if (-not [string]::IsNullOrWhiteSpace($Serial) -and ($lineSerial -ne $Serial)) { continue }
        $lineState = ''
        if ($parts.Count -ge 2) { $lineState = [string]$parts[1] }
        $lineStateLower = $lineState.ToLowerInvariant()
        if ($knownStates -contains $lineStateLower) {
            $state = $lineStateLower
            $detail = ConvertTo-AsciiText -Text $line -MaxChars 200
        } else {
            $state = 'absent'
            $detail = ConvertTo-AsciiText -Text ('serial listed with state ' + $lineState) -MaxChars 200
        }
        break
    }
    $res.state = $state
    $res.detail = $detail
    return $res
}

function Get-FastbootEvidence {
    param(
        [string]$FastbootPath = '',
        [int]$TimeoutMs = 3000
    )
    $res = [pscustomobject]@{
        available = $false
        state = 'unavailable'
        detail = 'fastboot tool not found'
    }
    if ([string]::IsNullOrWhiteSpace($FastbootPath)) { return $res }
    $res.available = $true
    $run = Invoke-ReadonlyCommand -FilePath $FastbootPath -Arguments 'devices' -TimeoutMs $TimeoutMs
    if ($run.timed_out) {
        $res.state = 'timeout'
        $res.detail = 'fastboot devices timed out'
        return $res
    }
    if ($run.exit_code -ne 0) {
        $res.state = 'error'
        $res.detail = 'fastboot devices exit ' + [string]$run.exit_code
        if (-not [string]::IsNullOrWhiteSpace($run.stderr)) { $res.detail = $res.detail + ': ' + $run.stderr }
        return $res
    }
    $found = ''
    foreach ($rawLine in @($run.raw_stdout -split "`n")) {
        $line = ([string]$rawLine).Trim()
        if ($line.Length -gt 0) { $found = $line; break }
    }
    if ($found.Length -gt 0) {
        $res.state = 'present'
        $res.detail = ConvertTo-AsciiText -Text $found -MaxChars 200
    } else {
        $res.state = 'absent'
        $res.detail = 'no fastboot devices'
    }
    return $res
}

# ---------------------------------------------------------------------------
# Kernel debugger evidence: out.log tail (shared read), process, in.txt, break
# ---------------------------------------------------------------------------

function Read-KdOutLog {
    param(
        [string]$Path = '',
        [int]$MaxBytes = 65536,
        [int]$MaxLines = 250
    )
    $res = [pscustomobject]@{
        exists = $false
        bytes = 0
        age_s = -1
        tail_lines = @()
        read_error = ''
    }
    if ([string]::IsNullOrWhiteSpace($Path)) {
        $res.read_error = 'empty log path'
        return $res
    }
    try {
        $info = New-Object System.IO.FileInfo($Path)
        if (-not $info.Exists) { return $res }
        $res.exists = $true
        $res.bytes = [int]$info.Length
        $res.age_s = [int][Math]::Round(((Get-Date) - $info.LastWriteTime).TotalSeconds, 0)
        $stream = $null
        try {
            $share = [System.IO.FileShare]::ReadWrite -bor [System.IO.FileShare]::Delete
            $stream = New-Object System.IO.FileStream($Path, [System.IO.FileMode]::Open, [System.IO.FileAccess]::Read, $share)
            $length = $stream.Length
            $start = [Math]::Max(0, $length - $MaxBytes)
            [void]$stream.Seek($start, [System.IO.SeekOrigin]::Begin)
            $count = [int]($length - $start)
            $buffer = New-Object byte[] $count
            $read = 0
            while ($read -lt $count) {
                $n = $stream.Read($buffer, $read, $count - $read)
                if ($n -le 0) { break }
                $read = $read + $n
            }
            $text = [System.Text.Encoding]::UTF8.GetString($buffer, 0, $read)
            $text = $text -replace "`r`n", "`n"
            $text = $text -replace "`r", "`n"
            $allLines = @($text -split "`n")
            if ($allLines.Count -gt $MaxLines) {
                $first = $allLines.Count - $MaxLines
                $res.tail_lines = @($allLines[$first..($allLines.Count - 1)])
            } else {
                $res.tail_lines = $allLines
            }
        } finally {
            if ($null -ne $stream) { try { $stream.Dispose() } catch { } }
        }
    } catch {
        $res.read_error = ConvertTo-AsciiText -Text ('read error: ' + $_.Exception.Message) -MaxChars 200
        $res.tail_lines = @()
    }
    return $res
}

function Get-KdLastEvent {
    param([string[]]$Lines = @())
    $res = [pscustomobject]@{
        last_event = 'unknown'
        bugcheck_code = ''
    }
    if ($null -eq $Lines) { return $res }
    if ($Lines.Count -eq 0) { return $res }

    $bestEvent = ''
    $bestIndex = -1
    $bestPriority = 0
    $bugcheckCode = ''

    for ($i = 0; $i -lt $Lines.Count; $i++) {
        $line = $Lines[$i]
        if ($null -eq $line) { continue }
        $trim = ([string]$line).Trim()
        if ($trim.Length -eq 0) { continue }

        $event = ''
        $priority = 0

        # bugcheck markers (priority 4)
        # Recognized forms:
        #   "A fatal system error has occurred."        (kd re-entered on crash)
        #   "*** Fatal System Error: 0x00000124"        (kd bugcheck banner, no .bugcheck needed)
        #   "0: kd> Bugcheck code 00000124"             (.bugcheck query output)
        # Because lines are scanned in file order, the last code-bearing marker
        # wins; a later ".bugcheck" line therefore overrides an earlier banner.
        if ($trim -match 'A fatal system error has occurred') {
            $event = 'bugcheck'
            $priority = 4
        }
        $bugMatch = [regex]::Match($trim, 'Bugcheck code\s+([0-9A-Fa-f]+)')
        if ($bugMatch.Success) {
            $event = 'bugcheck'
            $priority = 4
            $bugcheckCode = $bugMatch.Groups[1].Value.ToUpperInvariant()
        }
        $fatalMatch = [regex]::Match($trim, '\*+\s*Fatal System Error:\s*0x([0-9A-Fa-f]+)')
        if ($fatalMatch.Success) {
            $event = 'bugcheck'
            $priority = 4
            $bugcheckCode = $fatalMatch.Groups[1].Value.ToUpperInvariant()
        }

        # shutdown / reconnect markers (priorities 5 and 6)
        if ($trim -match 'Shutdown occurred') {
            if ($priority -lt 5) { $event = 'shutdown'; $priority = 5 }
        }
        if ($trim -match 'Waiting to reconnect') {
            if ($priority -lt 6) { $event = 'reconnect'; $priority = 6 }
        }

        # stopped markers (priority 3)
        # IMPORTANT: the kdwrap wrapper echo ">>> [break-in]" is written BEFORE
        # the Ctrl+C injection (tools/kd/kdwrap.ps1) and can appear even when the
        # break-in fails or is bypassed. It is therefore NOT stop evidence and is
        # deliberately ignored here. A trailing bare "0: kd>" prompt is ignored
        # too (post-exit flush artifact, researcher finding F3). Only the real
        # debugger stop output counts:
        #   "Break instruction exception - code 80000003 (first chance)"
        # It wins only when it is the latest marker; a later ">>> g", connection
        # or shutdown/reconnect line supersedes it by line index.
        if ($trim -match 'Break instruction exception - code 80000003') {
            if ($priority -lt 3) { $event = 'stopped'; $priority = 3 }
        }

        # connected markers (priority 2)
        if (($trim -match 'Connected to target') -or ($trim -match 'KDTARGET: Refreshing KD connection') -or ($trim -match 'DebugService2')) {
            if ($priority -lt 2) { $event = 'connected'; $priority = 2 }
        }

        # wrapper continue marker (priority 1)
        if ($trim -match '^>>>\s+g\s*$') {
            if ($priority -lt 1) { $event = 'running'; $priority = 1 }
        }

        if ($event.Length -gt 0) {
            if (($i -gt $bestIndex) -or (($i -eq $bestIndex) -and ($priority -gt $bestPriority))) {
                $bestIndex = $i
                $bestEvent = $event
                $bestPriority = $priority
            }
        }
    }

    # NOTE (researcher finding F3): a trailing bare "0: kd>" / "kd>" line is NOT
    # stop evidence. In archive logs such a line is a post-exit buffered-flush
    # artifact of kdwrap's async OutputDataReceived, preceded by ">>> g" and
    # "kd exited <code>", not a live debugger waiting for input. It is therefore
    # ignored here; only the real break line above can produce 'stopped'.
    if ($bestEvent.Length -eq 0) { $bestEvent = 'unknown' }

    $res.last_event = $bestEvent
    $res.bugcheck_code = $bugcheckCode
    return $res
}

function Get-KdProcessInfo {
    $res = [pscustomobject]@{
        present = $false
        pid = 0
        name = ''
    }
    try {
        $procs = @(Get-Process -Name 'kd', 'kd.exe' -ErrorAction SilentlyContinue | Where-Object { $null -ne $_ })
        if ($procs.Count -gt 0) {
            $res.present = $true
            try { $res.pid = [int]$procs[0].Id } catch { $res.pid = 0 }
            try { $res.name = [string]$procs[0].ProcessName } catch { $res.name = '' }
        }
    } catch {
        $res.present = $false
    }
    return $res
}

# ---------------------------------------------------------------------------
# Pure state classifier (unit-testable, no side effects)
# Evidence shape:
#   @{ adb = @{ state = 'absent'; serial = 'ELISH_SERIAL' }
#      fastboot = @{ state = 'absent' }
#      windows = @{ ssh = $false; ping = $false; tcp22 = $false; arp_match = $false }
#      kd = @{ process = $false; outlog_exists = $true; outlog_age_s = 120;
#              last_event = 'reconnect'; bugcheck_code = '' } }
# kd fresh = outlog_exists AND outlog_age_s >= 0 AND outlog_age_s <= KdFreshSeconds.
# ---------------------------------------------------------------------------

function Get-EvidenceValue {
    param(
        [object]$Object = $null,
        [string]$Name = '',
        [object]$Default = $null
    )
    if (($null -eq $Object) -or [string]::IsNullOrWhiteSpace($Name)) { return $Default }
    if ($Object -is [System.Collections.IDictionary]) {
        if ($Object.Contains($Name)) { return $Object[$Name] }
        return $Default
    }
    $prop = $Object.PSObject.Properties[$Name]
    if ($null -ne $prop) { return $prop.Value }
    return $Default
}

function Get-DevStatusState {
    param(
        [object]$Evidence = $null,
        [int]$KdFreshSeconds = 900
    )

    $adb = Get-EvidenceValue -Object $Evidence -Name 'adb' -Default $null
    $adbState = ([string](Get-EvidenceValue -Object $adb -Name 'state' -Default 'absent')).Trim().ToLowerInvariant()
    $adbSerial = [string](Get-EvidenceValue -Object $adb -Name 'serial' -Default '')

    $fastboot = Get-EvidenceValue -Object $Evidence -Name 'fastboot' -Default $null
    $fastbootState = ([string](Get-EvidenceValue -Object $fastboot -Name 'state' -Default 'absent')).Trim().ToLowerInvariant()

    $windows = Get-EvidenceValue -Object $Evidence -Name 'windows' -Default $null
    $sshOk = [bool](Get-EvidenceValue -Object $windows -Name 'ssh' -Default $false)
    $pingOk = [bool](Get-EvidenceValue -Object $windows -Name 'ping' -Default $false)
    $tcp22Ok = [bool](Get-EvidenceValue -Object $windows -Name 'tcp22' -Default $false)
    $arpMatch = [bool](Get-EvidenceValue -Object $windows -Name 'arp_match' -Default $false)

    $kd = Get-EvidenceValue -Object $Evidence -Name 'kd' -Default $null
    $kdProcess = [bool](Get-EvidenceValue -Object $kd -Name 'process' -Default $false)
    $outlogExists = [bool](Get-EvidenceValue -Object $kd -Name 'outlog_exists' -Default $false)
    $outlogAge = -1.0
    $ageRaw = Get-EvidenceValue -Object $kd -Name 'outlog_age_s' -Default -1
    if ($null -ne $ageRaw) {
        try { $outlogAge = [double]$ageRaw } catch { $outlogAge = -1.0 }
    }
    $lastEvent = ([string](Get-EvidenceValue -Object $kd -Name 'last_event' -Default 'unknown')).Trim().ToLowerInvariant()
    $bugcheckCode = [string](Get-EvidenceValue -Object $kd -Name 'bugcheck_code' -Default '')

    $kdFresh = $outlogExists -and ($outlogAge -ge 0) -and ($outlogAge -le $KdFreshSeconds)
    $kdAttachedRunning = $kdProcess -and $kdFresh -and (($lastEvent -eq 'connected') -or ($lastEvent -eq 'running') -or ($lastEvent -eq 'continue'))

    $state = 'ABSENT'
    $reason = 'no evidence of android, fastboot or windows'

    if (($adbState -eq 'device') -or ($adbState -eq 'recovery') -or ($adbState -eq 'unauthorized') -or ($adbState -eq 'offline') -or ($adbState -eq 'sideload')) {
        $state = 'ANDROID'
        if ([string]::IsNullOrWhiteSpace($adbSerial)) {
            $reason = 'adb ' + $adbState
        } else {
            $reason = 'adb ' + $adbState + ' for ' + $adbSerial
        }
    } elseif ($fastbootState -eq 'present') {
        $state = 'FASTBOOT'
        $reason = 'fastboot device present'
    } elseif ($sshOk) {
        if ($kdAttachedRunning) {
            $state = 'WINDOWS_UP_UNDER_KD'
            $reason = 'ssh ok; kd attached and running'
        } else {
            $state = 'WINDOWS_UP'
            $reason = 'ssh ok'
        }
    } elseif ($kdFresh -and ($lastEvent -eq 'bugcheck')) {
        $state = 'KD_BUGCHECK'
        if ([string]::IsNullOrWhiteSpace($bugcheckCode)) {
            $reason = 'kd bugcheck in fresh log'
        } else {
            $reason = 'kd bugcheck code ' + $bugcheckCode
        }
    } elseif ($kdFresh -and ($lastEvent -eq 'stopped')) {
        $state = 'KD_STOPPED'
        $reason = 'kd stopped in fresh log'
    } elseif ($kdAttachedRunning) {
        $state = 'WINDOWS_UP_UNDER_KD'
        $reason = 'kd attached and running; ssh not confirmed'
    } elseif ($pingOk -or $tcp22Ok) {
        $state = 'REBOOTING_OR_UNKNOWN'
        $reason = 'windows network reachable, ssh not'
    } elseif ($kdFresh -and (($lastEvent -eq 'shutdown') -or ($lastEvent -eq 'reconnect'))) {
        $state = 'REBOOTING_OR_UNKNOWN'
        $reason = 'kd last event ' + $lastEvent + ' in fresh log'
    } elseif ($arpMatch) {
        $state = 'REBOOTING_OR_UNKNOWN'
        $reason = 'arp match only (stale arp entry)'
    }

    return [pscustomobject]@{
        state = $state
        reason = $reason
    }
}

# ---------------------------------------------------------------------------
# Windows evidence: arp match, ping, tcp/22, one ssh echo probe
# ---------------------------------------------------------------------------

function Get-WindowsEvidence {
    param(
        [string]$Ip = '192.0.2.1',
        [string]$Mac = '02:00:00:00:00:00',
        [string]$SshExe = '',
        [string]$SshUser = 'user',
        [string]$SshHostAlias = '192.0.2.1',
        [string]$SshKeyPath = 'C:\elish-pc\secrets\elish_ed25519',
        [string]$SshKnownHostsPath = 'C:\elish-pc\secrets\known_hosts.elish',
        [int]$PingTimeoutMs = 2500,
        [int]$TcpTimeoutMs = 2500,
        [int]$SshTimeoutMs = 3000
    )

    $sysRoot = $env:SystemRoot
    if ([string]::IsNullOrWhiteSpace($sysRoot)) { $sysRoot = 'C:\Windows' }
    $pingExe = Resolve-ToolPath -Explicit '' -Name 'ping' -Preferred @((Join-Path $sysRoot 'System32\ping.exe'))
    $arpExe = Resolve-ToolPath -Explicit '' -Name 'arp' -Preferred @((Join-Path $sysRoot 'System32\arp.exe'))
    $macNorm = ConvertTo-NormalizedMac -Mac $Mac

    # 1. ARP table: find the tablet MAC and its current IP.
    $arpMatch = $false
    $arpIp = ''
    if (-not [string]::IsNullOrWhiteSpace($arpExe)) {
        try {
            $arpRun = Invoke-ReadonlyCommand -FilePath $arpExe -Arguments '-a' -TimeoutMs 2000
            if ((-not $arpRun.timed_out) -and ($arpRun.exit_code -eq 0)) {
                $arpPattern = '^\s*(\d{1,3}(?:\.\d{1,3}){3})\s+([0-9A-Fa-f]{2}(?:[-:][0-9A-Fa-f]{2}){5})'
                foreach ($arpLine in @($arpRun.raw_stdout -split "`n")) {
                    $match = [regex]::Match([string]$arpLine, $arpPattern)
                    if (-not $match.Success) { continue }
                    $foundIp = [string]$match.Groups[1].Value
                    $foundMac = ConvertTo-NormalizedMac -Mac ([string]$match.Groups[2].Value)
                    if ($foundMac -ne $macNorm) { continue }
                    if ($foundIp -eq $Ip) { $arpMatch = $true; $arpIp = $Ip; break }
                    if ([string]::IsNullOrWhiteSpace($arpIp)) { $arpMatch = $true; $arpIp = $foundIp }
                }
            }
        } catch {
            $arpMatch = $false
        }
    }
    $ipSource = 'default'
    $targetIp = $Ip
    if ($arpMatch -and (-not [string]::IsNullOrWhiteSpace($arpIp)) -and ($arpIp -ne $Ip)) {
        $ipSource = 'arp'
        $targetIp = $arpIp
    }

    # 2. ICMP echo: success is exit code 0 AND a TTL token in stdout.
    $pingOk = $false
    $pingMs = 0
    if ((-not [string]::IsNullOrWhiteSpace($pingExe)) -and ($targetIp -match '^\d{1,3}(\.\d{1,3}){3}$')) {
        $pingSw = [System.Diagnostics.Stopwatch]::StartNew()
        try {
            $pingRun = Invoke-ReadonlyCommand -FilePath $pingExe -Arguments ('-n 1 -w 1500 ' + $targetIp) -TimeoutMs $PingTimeoutMs
            if ((-not $pingRun.timed_out) -and ($pingRun.exit_code -eq 0) -and ($pingRun.raw_stdout -match 'TTL[= ]')) {
                $pingOk = $true
            }
        } catch {
            $pingOk = $false
        } finally {
            $pingSw.Stop()
            $pingMs = [int]$pingSw.ElapsedMilliseconds
        }
    }

    # 3. Raw TCP connect to port 22 (closed immediately, no data sent).
    $tcpOk = $false
    $tcpMs = 0
    if ($targetIp -match '^\d{1,3}(\.\d{1,3}){3}$') {
        $tcpSw = [System.Diagnostics.Stopwatch]::StartNew()
        $tcpClient = $null
        try {
            $tcpClient = New-Object System.Net.Sockets.TcpClient
            $connectTask = $tcpClient.ConnectAsync($targetIp, 22)
            $finished = $connectTask.Wait($TcpTimeoutMs)
            if ($finished) {
                if ((-not $connectTask.IsFaulted) -and (-not $connectTask.IsCanceled)) {
                    $tcpOk = [bool]$tcpClient.Connected
                }
            }
        } catch {
            $tcpOk = $false
        } finally {
            $tcpSw.Stop()
            $tcpMs = [int]$tcpSw.ElapsedMilliseconds
            if ($null -ne $tcpClient) { try { $tcpClient.Close() } catch { } }
        }
    }

    # 4. One ssh probe, only when TCP/22 succeeded.
    $sshOk = $false
    $sshMs = 0
    $sshSkipped = $true
    $sshError = ''
    if ($tcpOk -and (-not [string]::IsNullOrWhiteSpace($SshExe))) {
        $sshSkipped = $false
        $sshArgList = @('-o', 'BatchMode=yes', '-o', 'ConnectTimeout=3', '-o', ('HostKeyAlias=' + $SshHostAlias))
        if (-not [string]::IsNullOrWhiteSpace($SshKnownHostsPath)) {
            if (Test-Path -LiteralPath $SshKnownHostsPath) {
                $sshArgList += @('-o', ('UserKnownHostsFile=' + $SshKnownHostsPath))
            }
        }
        if (-not [string]::IsNullOrWhiteSpace($SshKeyPath)) {
            $sshArgList += @('-i', $SshKeyPath)
        }
        $sshArgList += @(($SshUser + '@' + $targetIp), 'echo ok')
        $sshArgLine = (@($sshArgList) | ForEach-Object {
            $argText = [string]$_
            if ($argText -match '\s') { '"' + $argText + '"' } else { $argText }
        }) -join ' '
        $sshSw = [System.Diagnostics.Stopwatch]::StartNew()
        try {
            $sshRun = Invoke-ReadonlyCommand -FilePath $SshExe -Arguments $sshArgLine -TimeoutMs $SshTimeoutMs
            if ($sshRun.timed_out) {
                $sshError = 'ssh timeout'
            } elseif (($sshRun.exit_code -eq 0) -and (([string]$sshRun.raw_stdout).Trim().IndexOf('ok', [System.StringComparison]::OrdinalIgnoreCase) -ge 0)) {
                $sshOk = $true
            } else {
                $sshError = ConvertTo-AsciiText -Text ('ssh exit ' + [string]$sshRun.exit_code + ' ' + $sshRun.stderr) -MaxChars 200
            }
        } catch {
            $sshError = ConvertTo-AsciiText -Text ('ssh exception: ' + $_.Exception.Message) -MaxChars 200
        } finally {
            $sshSw.Stop()
            $sshMs = [int]$sshSw.ElapsedMilliseconds
        }
    }

    return [pscustomobject]@{
        ip = $targetIp
        ip_source = $ipSource
        mac = $macNorm
        arp_match = $arpMatch
        ping = $pingOk
        ping_ms = $pingMs
        tcp22 = $tcpOk
        tcp22_ms = $tcpMs
        ssh = $sshOk
        ssh_ms = $sshMs
        ssh_skipped = $sshSkipped
        ssh_error = $sshError
    }
}

# ---------------------------------------------------------------------------
# Report assembly
# ---------------------------------------------------------------------------

function Invoke-DevStatusReport {
    param(
        [string]$KdDir = 'C:\kd',
        [string]$TabletIp = '192.0.2.1',
        [string]$TabletMac = '02:00:00:00:00:00',
        [string]$AdbSerial = 'ELISH_SERIAL',
        [string]$SshUser = 'user',
        [string]$SshHostAlias = '192.0.2.1',
        [string]$SshKeyPath = 'C:\elish-pc\secrets\elish_ed25519',
        [string]$SshKnownHostsPath = 'C:\elish-pc\secrets\known_hosts.elish',
        [int]$KdFreshSeconds = 900,
        [string]$AdbPath = '',
        [string]$FastbootPath = '',
        [string]$SshPath = ''
    )

    # Kernel debugger evidence first: local and cheap.
    $kdSw = [System.Diagnostics.Stopwatch]::StartNew()
    $kdProc = [pscustomobject]@{ present = $false; pid = 0; name = '' }
    $kdLog = [pscustomobject]@{ exists = $false; bytes = 0; age_s = -1; tail_lines = @(); read_error = '' }
    $kdEvent = [pscustomobject]@{ last_event = 'unknown'; bugcheck_code = '' }
    $inTxt = $false
    $inTxtAge = -1
    $breakPending = $false
    try {
        $kdProc = Get-KdProcessInfo
        $outLogPath = Join-Path -Path $KdDir -ChildPath 'out.log'
        $kdLog = Read-KdOutLog -Path $outLogPath
        $kdEvent = Get-KdLastEvent -Lines $kdLog.tail_lines
        $inTxtPath = Join-Path -Path $KdDir -ChildPath 'in.txt'
        try {
            if (Test-Path -LiteralPath $inTxtPath) {
                $inTxt = $true
                $inTxtInfo = New-Object System.IO.FileInfo($inTxtPath)
                if ($inTxtInfo.Exists) {
                    $inTxtAge = [int][Math]::Round(((Get-Date) - $inTxtInfo.LastWriteTime).TotalSeconds, 0)
                }
            }
        } catch {
            $inTxt = $false
        }
        $breakPath = Join-Path -Path $KdDir -ChildPath 'break'
        try { $breakPending = [bool](Test-Path -LiteralPath $breakPath) } catch { $breakPending = $false }
    } catch {
        $kdLog = [pscustomobject]@{
            exists = $false
            bytes = 0
            age_s = -1
            tail_lines = @()
            read_error = (ConvertTo-AsciiText -Text ('kd check error: ' + $_.Exception.Message) -MaxChars 200)
        }
    }
    $kdSw.Stop()

    # adb evidence.
    $adbSw = [System.Diagnostics.Stopwatch]::StartNew()
    $adbExe = Resolve-ToolPath -Explicit $AdbPath -Name 'adb' -Preferred @()
    try {
        $adb = Get-AdbEvidence -AdbPath $adbExe -Serial $AdbSerial -TimeoutMs 3000
    } catch {
        $adb = [pscustomobject]@{
            available = $false
            state = 'error'
            serial = $AdbSerial
            detail = (ConvertTo-AsciiText -Text ('adb check error: ' + $_.Exception.Message) -MaxChars 200)
        }
    }
    $adbSw.Stop()

    # fastboot evidence.
    $fastbootSw = [System.Diagnostics.Stopwatch]::StartNew()
    $fastbootExe = Resolve-ToolPath -Explicit $FastbootPath -Name 'fastboot' -Preferred @()
    try {
        $fastboot = Get-FastbootEvidence -FastbootPath $fastbootExe -TimeoutMs 3000
    } catch {
        $fastboot = [pscustomobject]@{
            available = $false
            state = 'error'
            detail = (ConvertTo-AsciiText -Text ('fastboot check error: ' + $_.Exception.Message) -MaxChars 200)
        }
    }
    $fastbootSw.Stop()

    # Windows evidence: arp, ping, tcp22, ssh.
    $windowsSw = [System.Diagnostics.Stopwatch]::StartNew()
    $sshExe = Resolve-ToolPath -Explicit $SshPath -Name 'ssh' -Preferred @('C:\WINDOWS\System32\OpenSSH\ssh.exe')
    try {
        $windows = Get-WindowsEvidence -Ip $TabletIp -Mac $TabletMac -SshExe $sshExe -SshUser $SshUser -SshHostAlias $SshHostAlias -SshKeyPath $SshKeyPath -SshKnownHostsPath $SshKnownHostsPath
    } catch {
        $windows = [pscustomobject]@{
            ip = $TabletIp
            ip_source = 'default'
            mac = (ConvertTo-NormalizedMac -Mac $TabletMac)
            arp_match = $false
            ping = $false
            ping_ms = 0
            tcp22 = $false
            tcp22_ms = 0
            ssh = $false
            ssh_ms = 0
            ssh_skipped = $true
            ssh_error = (ConvertTo-AsciiText -Text ('windows check error: ' + $_.Exception.Message) -MaxChars 200)
        }
    }
    $windowsSw.Stop()

    # Pure classification from evidence.
    $evidence = @{
        adb = @{ state = [string]$adb.state; serial = [string]$AdbSerial; available = [bool]$adb.available }
        fastboot = @{ state = [string]$fastboot.state; available = [bool]$fastboot.available }
        windows = @{ ssh = [bool]$windows.ssh; ping = [bool]$windows.ping; tcp22 = [bool]$windows.tcp22; arp_match = [bool]$windows.arp_match; ip = [string]$windows.ip }
        kd = @{
            process = [bool]$kdProc.present
            outlog_exists = [bool]$kdLog.exists
            outlog_age_s = [int]$kdLog.age_s
            last_event = [string]$kdEvent.last_event
            bugcheck_code = [string]$kdEvent.bugcheck_code
        }
    }
    $verdict = Get-DevStatusState -Evidence $evidence -KdFreshSeconds $KdFreshSeconds

    $hostName = $env:COMPUTERNAME
    if ([string]::IsNullOrWhiteSpace($hostName)) { $hostName = 'unknown' }
    $hostName = ConvertTo-AsciiText -Text $hostName -MaxChars 64
    $timeText = (Get-Date).ToString('yyyy-MM-ddTHH:mm:sszzz')

    $report = [ordered]@{
        tool = 'devstatus'
        version = 1
        time = $timeText
        host = $hostName
        state = [string]$verdict.state
        reason = (ConvertTo-AsciiText -Text ([string]$verdict.reason) -MaxChars 300)
        adb = [ordered]@{
            available = [bool]$adb.available
            state = [string]$adb.state
            serial = [string]$AdbSerial
            detail = (ConvertTo-AsciiText -Text ([string]$adb.detail) -MaxChars 200)
        }
        fastboot = [ordered]@{
            available = [bool]$fastboot.available
            state = [string]$fastboot.state
            detail = (ConvertTo-AsciiText -Text ([string]$fastboot.detail) -MaxChars 200)
        }
        windows = [ordered]@{
            ip = [string]$windows.ip
            ip_source = [string]$windows.ip_source
            mac = [string]$windows.mac
            arp_match = [bool]$windows.arp_match
            ping = [bool]$windows.ping
            ping_ms = [int]$windows.ping_ms
            tcp22 = [bool]$windows.tcp22
            tcp22_ms = [int]$windows.tcp22_ms
            ssh = [bool]$windows.ssh
            ssh_ms = [int]$windows.ssh_ms
            ssh_skipped = [bool]$windows.ssh_skipped
            ssh_error = (ConvertTo-AsciiText -Text ([string]$windows.ssh_error) -MaxChars 200)
        }
        kd = [ordered]@{
            process = [bool]$kdProc.present
            pid = [int]$kdProc.pid
            outlog_exists = [bool]$kdLog.exists
            outlog_age_s = [int]$kdLog.age_s
            outlog_bytes = [int]$kdLog.bytes
            in_txt = [bool]$inTxt
            in_txt_age_s = [int]$inTxtAge
            break_pending = [bool]$breakPending
            last_event = [string]$kdEvent.last_event
            bugcheck_code = [string]$kdEvent.bugcheck_code
            read_error = (ConvertTo-AsciiText -Text ([string]$kdLog.read_error) -MaxChars 200)
        }
        checks_ms = [ordered]@{
            adb = [int]$adbSw.ElapsedMilliseconds
            fastboot = [int]$fastbootSw.ElapsedMilliseconds
            windows = [int]$windowsSw.ElapsedMilliseconds
            kd = [int]$kdSw.ElapsedMilliseconds
            total = 0
        }
    }
    return $report
}

# ---------------------------------------------------------------------------
# MAIN (skipped when the file is dot-sourced or DEVSTATUS_NO_MAIN=1)
# ---------------------------------------------------------------------------

$devStatusShouldRun = ($MyInvocation.InvocationName -ne '.') -and ($env:DEVSTATUS_NO_MAIN -ne '1')
if ($devStatusShouldRun) {
    $exitCode = 0
    $totalSw = [System.Diagnostics.Stopwatch]::StartNew()
    try {
        $report = Invoke-DevStatusReport -KdDir $KdDir -TabletIp $TabletIp -TabletMac $TabletMac -AdbSerial $AdbSerial -SshUser $SshUser -SshHostAlias $SshHostAlias -SshKeyPath $SshKeyPath -SshKnownHostsPath $SshKnownHostsPath -KdFreshSeconds $KdFreshSeconds -AdbPath $AdbPath -FastbootPath $FastbootPath -SshPath $SshPath
        $totalSw.Stop()
        $report['checks_ms']['total'] = [int]$totalSw.ElapsedMilliseconds
    } catch {
        $totalSw.Stop()
        $exitCode = 1
        $errHost = $env:COMPUTERNAME
        if ([string]::IsNullOrWhiteSpace($errHost)) { $errHost = 'unknown' }
        $errReason = ConvertTo-AsciiText -Text ('internal error: ' + $_.Exception.Message) -MaxChars 300
        $report = [ordered]@{
            tool = 'devstatus'
            version = 1
            time = (Get-Date).ToString('yyyy-MM-ddTHH:mm:sszzz')
            host = (ConvertTo-AsciiText -Text $errHost -MaxChars 64)
            state = 'REBOOTING_OR_UNKNOWN'
            reason = $errReason
            checks_ms = [ordered]@{ total = [int]$totalSw.ElapsedMilliseconds }
        }
    }

    $jsonLine = [string]($report | ConvertTo-Json -Compress -Depth 6)
    $jsonLine = [regex]::Replace($jsonLine, '[^\x20-\x7E]', '?')
    [Console]::Out.WriteLine($jsonLine)

    if ((-not $AsJson) -and ($exitCode -eq 0)) {
        $adbBlock = $report['adb']
        $fastbootBlock = $report['fastboot']
        $windowsBlock = $report['windows']
        $kdBlock = $report['kd']
        $summaryLines = @(
            ('STATE: ' + [string]$report['state']),
            ('  adb: available=' + [string]$adbBlock['available'] + ' state=' + [string]$adbBlock['state'] + ' serial=' + [string]$adbBlock['serial'] + ' detail=' + [string]$adbBlock['detail']),
            ('  fastboot: available=' + [string]$fastbootBlock['available'] + ' state=' + [string]$fastbootBlock['state'] + ' detail=' + [string]$fastbootBlock['detail']),
            ('  windows: ip=' + [string]$windowsBlock['ip'] + ' src=' + [string]$windowsBlock['ip_source'] + ' arp=' + [string]$windowsBlock['arp_match'] + ' ping=' + [string]$windowsBlock['ping'] + ' tcp22=' + [string]$windowsBlock['tcp22'] + ' ssh=' + [string]$windowsBlock['ssh']),
            ('  kd: process=' + [string]$kdBlock['process'] + ' pid=' + [string]$kdBlock['pid'] + ' outlog=' + [string]$kdBlock['outlog_exists'] + ' age_s=' + [string]$kdBlock['outlog_age_s'] + ' last_event=' + [string]$kdBlock['last_event']),
            ('  reason: ' + [string]$report['reason'])
        )
        foreach ($summaryLine in $summaryLines) {
            [Console]::Out.WriteLine([regex]::Replace([string]$summaryLine, '[^\x20-\x7E]', '?'))
        }
    }

    exit $exitCode
}
