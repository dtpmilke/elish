# kdv3-lib.ps1 - shared functions of kd harness v3 (host side, offline-testable).
# ASCII-only on purpose: PowerShell 5.1 reads .ps1 without BOM as ANSI.
# Dot-source:  . (Join-Path $PSScriptRoot 'kdv3-lib.ps1')

$script:KdV3Version = 'v3.0'

function Resolve-KdRoot {
    param([string]$Root)
    if (-not $Root) { $Root = $env:ELISH_KD_ROOT }
    if (-not $Root) { $Root = 'C:\kd' }
    return [IO.Path]::GetFullPath($Root)
}

function ConvertTo-KdUtc {
    param($Value)
    if ($null -eq $Value -or "$Value" -eq '') { return $null }
    if ($Value -is [DateTime]) { return $Value.ToUniversalTime() }
    try { return [DateTime]::Parse([string]$Value, [Globalization.CultureInfo]::InvariantCulture, [Globalization.DateTimeStyles]::RoundtripKind).ToUniversalTime() } catch { return $null }
}

function Write-KdTextAtomic {
    # tmp + Replace/Move; retries on sharing violations; throws only after all retries, never leaves the tmp file behind
    param([string]$Path, [string]$Text)
    $tmp = $Path + '.tmp' + $PID
    $last = $null
    for ($i = 0; $i -lt 4; $i++) {
        try {
            [IO.File]::WriteAllText($tmp, $Text, (New-Object Text.UTF8Encoding($false)))
            if (Test-Path -LiteralPath $Path) { [IO.File]::Replace($tmp, $Path, [NullString]::Value) }
            else { [IO.File]::Move($tmp, $Path) }
            return
        } catch { $last = $_; Start-Sleep -Milliseconds 50 }
    }
    try { if (Test-Path -LiteralPath $tmp) { Remove-Item -LiteralPath $tmp -Force -ErrorAction SilentlyContinue } } catch {}
    throw $last
}

function Write-KdJsonAtomic {
    param([string]$Path, $Value)
    Write-KdTextAtomic -Path $Path -Text (ConvertTo-Json -InputObject $Value -Depth 8)
}

function Write-KdJsonCreateNew {
    param([string]$Path, $Value)
    $json = ConvertTo-Json -InputObject $Value -Depth 8
    $fs = New-Object IO.FileStream($Path, [IO.FileMode]::CreateNew, [IO.FileAccess]::Write, [IO.FileShare]::Read)
    try { $w = New-Object IO.StreamWriter($fs, (New-Object Text.UTF8Encoding($false))); try { $w.Write($json); $w.Flush() } finally { $w.Dispose() } } finally { $fs.Dispose() }
}

function Read-KdJson {
    param([string]$Path)
    for ($i = 0; $i -lt 12; $i++) {
        if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) { Start-Sleep -Milliseconds 40; continue }
        try {
            $fs = [IO.File]::Open($Path, [IO.FileMode]::Open, [IO.FileAccess]::Read, ([IO.FileShare]::ReadWrite -bor [IO.FileShare]::Delete))
            try { $sr = New-Object IO.StreamReader($fs, [Text.Encoding]::UTF8); $t = $sr.ReadToEnd() } finally { $fs.Dispose() }
            if ($t.Trim()) { return ($t | ConvertFrom-Json) }
        } catch { Start-Sleep -Milliseconds 50 }
    }
    return $null
}

function Get-KdProcStartTicks {
    param([int]$ProcId)
    try { return (Get-Process -Id $ProcId -ErrorAction Stop).StartTime.ToUniversalTime().Ticks } catch { return 0 }
}

function Test-KdProcAlive {
    # StartTicks (UTC) guards against PID reuse; 0/$null = do not check.
    param([int]$ProcId, $StartTicks = 0)
    if ($ProcId -le 0) { return $false }
    $p = Get-Process -Id $ProcId -ErrorAction SilentlyContinue
    if (-not $p) { return $false }
    if ($StartTicks -and [int64]$StartTicks -gt 0) {
        $t = 0; try { $t = $p.StartTime.ToUniversalTime().Ticks } catch { return ($p.ProcessName -in @('powershell','pwsh')) }   # 2026-11-16: StartTime unreadable (e.g. reused PID of svchost) -> alive only if it is a PowerShell process
        if ([Math]::Abs($t - [int64]$StartTicks) -gt 20000000) { return $false }   # > 2 s apart = other process
    }
    return $true
}

# ---------------------------------------------------------------- status (item 2)
function Get-KdStatus {
    param([string]$Root, [int]$StaleSeconds = 10)
    $Root = Resolve-KdRoot $Root
    $sp = Join-Path $Root 'status.json'
    $r = [ordered]@{ Root = $Root; Verdict = 'no_status'; Alive = $false; EffectiveState = 'unknown'; State = $null; HeartbeatAgeSeconds = $null
        WrapperPid = 0; KdPid = 0; KdAlive = $false; BootId = 0; BreakSeconds = 0; FrozenWarn = $false; FatalPhase = 0; FatalCollected = $false
        FatalFile = $null; Message = 'no status.json'; Raw = $null }
    $st = Read-KdJson $sp
    if (-not $st) { return [pscustomobject]$r }
    $r.Raw = $st; $r.State = [string]$st.State
    $wpid = 0; if ($st.WrapperPid) { $wpid = [int]$st.WrapperPid }
    $r.WrapperPid = $wpid
    $ticks = 0; if ($st.WrapperStartTicks) { $ticks = [int64]$st.WrapperStartTicks }
    $hb = ConvertTo-KdUtc $st.HeartbeatUtc
    if (-not $hb) { $hb = ConvertTo-KdUtc $st.UpdatedUtc }
    if ($hb) { $r.HeartbeatAgeSeconds = [Math]::Round(([DateTime]::UtcNow - $hb).TotalSeconds, 1) }
    $walive = Test-KdProcAlive $wpid $ticks
    if ($st.KdPid) { $r.KdPid = [int]$st.KdPid; $r.KdAlive = (Test-KdProcAlive ([int]$st.KdPid) 0) }
    if (-not $walive) {
        $r.Verdict = 'wrapper_dead'; $r.EffectiveState = 'unknown_wrapper_dead'
        $r.Message = "wrapper pid $wpid is not running; status.json is stale (last State=$($st.State), heartbeat age $($r.HeartbeatAgeSeconds)s)"
    } elseif ($null -eq $r.HeartbeatAgeSeconds -or $r.HeartbeatAgeSeconds -gt $StaleSeconds) {
        $r.Verdict = 'status_stale'; $r.EffectiveState = 'unknown_status_stale'
        $r.Message = "wrapper pid $wpid is alive but heartbeat is $($r.HeartbeatAgeSeconds)s old (limit ${StaleSeconds}s): wrapper hung or busy"
    } else {
        $r.Verdict = 'ok'; $r.Alive = $true; $r.EffectiveState = [string]$st.State; $r.Message = 'ok'
    }
    if ($st.BootId) { $r.BootId = [int]$st.BootId }
    if ($st.FatalPhase) { $r.FatalPhase = [int]$st.FatalPhase }
    if ($st.FatalCollected) { $r.FatalCollected = [bool]$st.FatalCollected }
    $r.FatalFile = $st.FatalFile
    if ($r.Alive -and $r.State -eq 'break') {
        $bs = ConvertTo-KdUtc $st.BreakSinceUtc
        if ($bs) { $r.BreakSeconds = [int]([DateTime]::UtcNow - $bs).TotalSeconds }
        $lim = 30; if ($st.FrozenWarnSeconds) { $lim = [int]$st.FrozenWarnSeconds }
        $r.FrozenWarn = ($r.BreakSeconds -ge $lim)
    }
    return [pscustomobject]$r
}

# ---------------------------------------------------------------- log offsets (item 4)
# A log position token is "<gen>:<byte offset>". <gen> comes from out.gen (bumped by the
# wrapper on every rotation of out.log), so a token taken before a rotation is detected.
function Get-KdLogGen {
    # -1 = unknown (file missing is 0; empty/garbled after retries is -1, never silently 0)
    param([string]$Root)
    $p = Join-Path $Root 'out.gen'
    if (-not (Test-Path -LiteralPath $p)) { return 0 }
    for ($i = 0; $i -lt 8; $i++) {
        try {
            $fs = [IO.File]::Open($p, [IO.FileMode]::Open, [IO.FileAccess]::Read, ([IO.FileShare]::ReadWrite -bor [IO.FileShare]::Delete))
            try { $t = (New-Object IO.StreamReader($fs)).ReadToEnd().Trim() } finally { $fs.Dispose() }
            if ($t -match '^\d+$') { return [int]$t }
        } catch {}
        Start-Sleep -Milliseconds 25
    }
    return -1
}

function Get-KdLogCtime {
    param([string]$Root)
    $lp = Join-Path $Root 'out.log'
    try { return ([IO.FileInfo]$lp).CreationTimeUtc.Ticks } catch { return 0 }
}

function Get-KdLogPos {
    # token "<gen>:<offset>:<creation ticks of out.log>"
    param([string]$Root)
    $Root = Resolve-KdRoot $Root
    $lp = Join-Path $Root 'out.log'
    $len = 0; try { if (Test-Path -LiteralPath $lp) { $len = ([IO.FileInfo]$lp).Length } } catch {}
    return ('{0}:{1}:{2}' -f (Get-KdLogGen $Root), $len, (Get-KdLogCtime $Root))
}

function Read-KdFileBytes {
    param([string]$Path, [int64]$Offset)
    $fs = [IO.File]::Open($Path, [IO.FileMode]::Open, [IO.FileAccess]::Read, ([IO.FileShare]::ReadWrite -bor [IO.FileShare]::Delete))
    try {
        if ($Offset -gt $fs.Length) { return @{ Text = ''; Length = $fs.Length; Beyond = $true } }
        [void]$fs.Seek($Offset, [IO.SeekOrigin]::Begin)
        $n = [int]($fs.Length - $Offset)
        $buf = New-Object byte[] $n
        $got = 0; while ($got -lt $n) { $k = $fs.Read($buf, $got, $n - $got); if ($k -le 0) { break }; $got += $k }
        return @{ Text = ([Text.Encoding]::UTF8.GetString($buf, 0, $got) -replace "`0", ''); Length = ($Offset + $got); Beyond = $false }
    } finally { $fs.Dispose() }
}

function Read-KdLogFrom {
    # returns @{ Text; Token; Rotated }. Rotation = generation changed OR the file was replaced (creation time changed).
    # Rotation happens only when the wrapper (re)starts kd; the old file is kept as log\out-g<gen>-<stamp>.log and its part
    # written AFTER the token is still returned (nothing is lost across a rotation).
    param([string]$Root, [string]$Token)
    $Root = Resolve-KdRoot $Root
    $lp = Join-Path $Root 'out.log'
    $gen = 0; $off = 0; $ct = 0
    if ($Token -match '^(\d+):(\d+)(?::(\d+))?$') { $gen = [int]$Matches[1]; $off = [int64]$Matches[2]; if ($Matches[3]) { $ct = [int64]$Matches[3] } }
    $cur = Get-KdLogGen $Root
    $curCt = Get-KdLogCtime $Root
    $rotated = $false
    if ($cur -ge 0 -and $cur -ne $gen) { $rotated = $true }
    elseif ($ct -gt 0 -and $curCt -gt 0 -and $ct -ne $curCt) { $rotated = $true }
    $curOut = $cur; if ($curOut -lt 0) { $curOut = $gen }
    $text = ''
    if ($rotated) {
        if ($cur -gt $gen) {
            $of = @(Get-ChildItem -LiteralPath (Join-Path $Root 'log') -Filter ("out-g{0}-*.log" -f $gen) -ErrorAction SilentlyContinue | Sort-Object Name | Select-Object -Last 1)
            if ($of.Count) { try { $r0 = Read-KdFileBytes $of[0].FullName $off; $text = $r0.Text } catch {} }
        }
        $off = 0
    }
    if (-not (Test-Path -LiteralPath $lp)) { return @{ Text = $text; Token = ('{0}:{1}:{2}' -f $curOut, 0, $curCt); Rotated = $rotated } }
    $r1 = Read-KdFileBytes $lp $off
    if ($r1.Beyond) { $r1 = Read-KdFileBytes $lp 0; $rotated = $true }
    return @{ Text = ($text + $r1.Text); Token = ('{0}:{1}:{2}' -f $curOut, $r1.Length, $curCt); Rotated = $rotated }
}

function Wait-KdLog {
    # Wait for a regex (Multiline) strictly in log text written AFTER $Token.
    param([string]$Root, [string]$Pattern, [string]$Token, [int]$TimeoutSeconds = 30, [int]$PollMs = 100)
    $Root = Resolve-KdRoot $Root
    if (-not $Token) { $Token = Get-KdLogPos $Root }
    $deadline = [DateTime]::UtcNow.AddSeconds($TimeoutSeconds)
    $acc = ''; $tok = $Token
    do {
        $r = Read-KdLogFrom -Root $Root -Token $tok
        $acc += $r.Text; $tok = $r.Token
        $m = [regex]::Match($acc, $Pattern, [Text.RegularExpressions.RegexOptions]::Multiline)
        if ($m.Success) {
            return [pscustomobject]@{ Found = $true; Match = $m.Value; Text = $acc; Token = $tok; StartToken = $Token }
        }
        Start-Sleep -Milliseconds $PollMs
    } while ([DateTime]::UtcNow -lt $deadline)
    return [pscustomobject]@{ Found = $false; Match = $null; Text = $acc; Token = $tok; StartToken = $Token }
}

# ---------------------------------------------------------------- command check (item 7)
function Split-KdParts {
    # split on ';' outside quotes and {} blocks (backslash-escaped quotes inside quotes are honoured)
    param([string]$Line)
    $parts = New-Object Collections.Generic.List[string]
    $sb = New-Object Text.StringBuilder
    $depth = 0; $inq = $false; $prev = [char]0
    foreach ($ch in $Line.ToCharArray()) {
        if ($ch -eq '"' -and -not ($inq -and $prev -eq '\')) { $inq = -not $inq }
        elseif (-not $inq) {
            if ($ch -eq '{') { $depth++ } elseif ($ch -eq '}') { $depth-- }
            elseif ($ch -eq ';' -and $depth -le 0) { $parts.Add($sb.ToString()); [void]$sb.Clear(); $prev = $ch; continue }
        }
        [void]$sb.Append($ch); $prev = $ch
    }
    $parts.Add($sb.ToString())
    return ,$parts.ToArray()
}

function Get-KdCommandAtoms {
    # every command that kd would run NOW: split on ';' '{' '}' outside quotes (so .if (1) {g} yields "g").
    # Text inside "..." is a string (e.g. the command of bp x "k; g" which runs LATER) and is not inspected.
    param([string]$Line)
    $atoms = New-Object Collections.Generic.List[string]
    $sb = New-Object Text.StringBuilder
    $inq = $false; $prev = [char]0
    foreach ($ch in $Line.ToCharArray()) {
        if ($ch -eq '"' -and -not ($inq -and $prev -eq '\')) { $inq = -not $inq; [void]$sb.Append($ch) }
        elseif (-not $inq -and ($ch -eq ';' -or $ch -eq '{' -or $ch -eq '}')) { $atoms.Add($sb.ToString()); [void]$sb.Clear() }
        else { [void]$sb.Append($ch) }
        $prev = $ch
    }
    $atoms.Add($sb.ToString())
    return ,$atoms.ToArray()
}

function Test-KdQuotesBalanced {
    param([string]$Line)
    $inq = $false; $prev = [char]0
    foreach ($ch in $Line.ToCharArray()) { if ($ch -eq '"' -and -not ($inq -and $prev -eq '\')) { $inq = -not $inq }; $prev = $ch }
    return (-not $inq)
}

function Convert-KdRegName {
    param([string]$Name)
    switch -Regex ($Name) { '^(?i:x30)$' { return 'lr' } '^(?i:x29)$' { return 'fp' } default { return $Name } }
}

function Expand-KdRegisterList {
    # "x0 x1 x2" / "x0,x1" -> "r x0, x1, x2" (comma form is the one seen working in kd logs)
    param([string[]]$Registers)
    $regs = @(); foreach ($r in $Registers) { foreach ($t in ($r -split '[\s,]+')) { if ($t) { $regs += (Convert-KdRegName $t) } } }
    if ($regs.Count -eq 0) { return 'r' }
    return ('r ' + ($regs -join ', '))
}

# commands that resume the target (g family incl. "g@$ra"), executed now
$script:KdResumeRx = '^(?i:g[hnuc]?)(?![\w!.`])'
# script-file execution can contain anything (incl. g)
$script:KdScriptRx = '^\$\$?(>a?)?<|^\$\$>|^\.(scriptrun|scriptload|scriptproviders)\b|^\.(source|read_file)\b'
# step commands: not a permanent resume, but the stop must be re-detected from the output
$script:KdStepRx = '^(?i:p|pa|pc|pt|t|ta|tc|tt|wt)(\s|$)'
# destructive without -AllowDanger
$script:KdDangerRx = '^(?i:q|qq|qd)(\s|$)|^\.(detach|kill|reboot|crash|restart|dump|writemem|kdfiles)\b|^(?i:e[bdwqafuvp]?|ed|eb|ew|eq|ea|eza|ezu|eu|ep|ef|f|fp)\s|^(?i:e[bdwqafuvp]?|f|fp)$|^!(?i:e[bdwqafuvp]?|ed|eb|ew|eq|ea|eu|ep|ef)(\s|$)'

function Test-KdCommandLine {
    # returns @{ Ok; Command; Errors; Warnings; Changed }
    param([string]$Line, [switch]$Normalize, [switch]$AllowDanger)
    $errs = New-Object Collections.Generic.List[string]
    $warn = New-Object Collections.Generic.List[string]
    if ($null -eq $Line -or $Line.Trim() -eq '') { $errs.Add('empty command'); return @{ Ok = $false; Command = $Line; Errors = $errs.ToArray(); Warnings = @(); Changed = $false } }
    if ($Line -match '[\r\n\0]') { $errs.Add('a command must be exactly one physical line') }
    if (-not (Test-KdQuotesBalanced $Line)) { $errs.Add('unbalanced double quote') }
    $o = @($Line.ToCharArray() | Where-Object { $_ -eq '{' }).Count; $c = @($Line.ToCharArray() | Where-Object { $_ -eq '}' }).Count
    if ($o -ne $c) { $errs.Add('unbalanced braces') }
    # every command kd runs now, including the ones inside { } blocks
    foreach ($atom in (Get-KdCommandAtoms $Line)) {
        $p = $atom.Trim()
        if (-not $p) { continue }
        if ($p -match $script:KdResumeRx) { $errs.Add("resume command '$p' is forbidden inside a request (also inside { } blocks and as g@`$ra): g is always sent as a SEPARATE request (-Continue / -Mode ContinueAfter)"); continue }
        if ($p -match $script:KdScriptRx) { $errs.Add("'$p' runs a script file that may contain g: forbidden in a request"); continue }
        if (-not $AllowDanger) {
            if ($p -match $script:KdDangerRx) { $errs.Add("'$p' is destructive (ends the session / writes memory / reboots): needs -AllowDanger"); continue }
            # writing a debugger pseudo-register ($t0..$t19) is not a write into the target: allowed; r x0=.. / r pc=.. / r $ip=.. need -AllowDanger
            if ($p -match '^(?i:r)\s+([^=]*)=') {
                $lhs = $Matches[1].Trim()
                if ($lhs -notmatch '^@?\$t([0-9]|1[0-9])$') { $errs.Add("'$p' writes a target register: needs -AllowDanger"); continue }
            }
        }
    }
    $newParts = @(); $changed = $false
    foreach ($raw in (Split-KdParts $Line)) {
        $p = $raw.Trim()
        if (-not $p) { continue }
        if ($p -match '^(?i:r)\s+(.+)$') {
            $body = $Matches[1].Trim()
            if ($body.StartsWith('/')) { $newParts += $p; continue }
            if ($body -match '=') {
                if ($body -notmatch '^[A-Za-z@$][\w@$.]*\s*=\s*\S') { $errs.Add("register assignment '$p': only one 'reg=value' is allowed in an r command") }
                $newParts += $p; continue
            }
            $tokens = @($body -split '[\s,]+' | Where-Object { $_ })
            $bad = @($tokens | Where-Object { $_ -notmatch '^[A-Za-z@$][\w@$.:]*$' })
            if ($bad.Count) { $errs.Add("bad register name(s) in '$p': " + ($bad -join ' ')); $newParts += $p; continue }
            $spaced = ($body -match '[^,\s]\s+[^,\s]')
            $hasX30 = @($tokens | Where-Object { $_ -match '^(?i:x30|x29)$' }).Count -gt 0
            if ($spaced -or $hasX30) {
                if ($Normalize) {
                    $np = Expand-KdRegisterList $tokens
                    $warn.Add("normalized '$p' -> '$np'"); $newParts += $np; $changed = $true; continue
                }
                if ($spaced) { $errs.Add("'$p': several registers separated by spaces give 'Syntax error' in this kd; use 'r x0, x1' (or -Normalize)") }
                if ($hasX30) { $errs.Add("'$p': x30/x29 are not register names in this kd, use lr/fp") }
            }
        }
        if ($p -match $script:KdStepRx) { $warn.Add("step command '$p': target state is re-detected from the output afterwards (not assumed break)") }
        $newParts += $p
    }
    $cmd = $Line.Trim()
    if ($changed) { $cmd = ($newParts -join '; ') }
    return @{ Ok = ($errs.Count -eq 0); Command = $cmd; Errors = $errs.ToArray(); Warnings = $warn.ToArray(); Changed = $changed }
}

function Get-KdLineKind {
    # classification of one kd output line: strong (target stopped), prompt (kd prompt, possibly glued to output), other.
    # Strong forms come from real logs (C:\kd\log\out-20261109-1743.log): bp hit, break exception event,
    # "module+0xNN:" / "module!func:" line after an event, ARM64 instruction line "fffff804`0a3135f0 d503237f pacibsp".
    param([string]$Line)
    $pfx = '^\s*(?:\d+:\s*)?(?:kd>\s*)?'
    if ($Line -match 'Breakpoint \d+ hit') { return 'strong' }
    if ($Line -match '(^|\s)Break instruction exception - code [0-9a-fA-F]+ \((first|second) chance\)') { return 'strong' }
    if ($Line -match 'exception - code [0-9a-fA-F]{8} \((first|second) chance\)') { return 'strong' }
    if ($Line -match 'nt!DebugService2|nt!DbgBreakPoint') { return 'strong' }
    if ($Line -match ($pfx + '[\w.$?@]+![\w@$?:<>~.`]+(\+0x[0-9a-fA-F]+)?:\s*$')) { return 'strong' }
    if ($Line -match ($pfx + '[\w.$]+\+0x[0-9a-fA-F]+:\s*$')) { return 'strong' }
    if ($Line -match ($pfx + '[0-9a-fA-F]{8}`[0-9a-fA-F]{8}\s+[0-9a-fA-F]{8}\s+[a-z]')) { return 'strong' }
    if ($Line -match '^\s*(\d+:\s*)?kd>') { return 'prompt' }
    return 'other'
}

function Test-KdAckInText {
    param([string]$Text, [string]$Marker)
    $escaped = [regex]::Escape($Marker)
    foreach ($line in ($Text -split "`r?`n")) {
        if ($line -match '^\s*>>>') { continue }
        if ($line -match ('^\s*(?:(?:\d+:\s*)?kd>\s*)*' + $escaped + '\s*$')) { return $true }
    }
    return $false
}

function Get-KdCmdErrors {
    param([string]$Text)
    $hard = @(); $soft = @()
    foreach ($line in ($Text -split "`r?`n")) {
        if ($line -match '^\s*>>>') { continue }
        # A prompt can be glued to a diagnostic. Strip prompts, but do not
        # mistake the echoed .echo/.printf input for an engine diagnostic.
        $diagnostic = $line -replace '^\s*(?:(?:\d+:\s*)?kd>\s*)+', ''
        if ($diagnostic -match '^\s*\.(echo|printf)(?:\s|$)') { continue }
        if ($line -match '\^\s+(Syntax|Bad register|Couldn.t resolve) error') { $hard += $line.Trim() }
        elseif ($line -match '\^\s+\w[\w ]* error in ') { $soft += $line.Trim() }
        elseif ($diagnostic -match '^\s*(?:Memory access error\b|Unable to read memory\b|Bad register error\s+(?:at|in)\b|Syntax error\b|(?:Could not|Couldn.t) resolve\b)') { $hard += $line.Trim() }
    }
    return @{ Hard = $hard; Soft = $soft }
}

# ---------------------------------------------------------------- send queue / lock (item 5)
function Enter-KdSendQueue {
    # FIFO tickets; the head ticket whose owner is alive IS the lock. Dead owners are removed.
    param([string]$Root, [int]$WaitSeconds = 60, [int]$PollMs = 150)
    $dir = Join-Path $Root 'requests\tickets'
    New-Item -ItemType Directory -Path $dir -Force | Out-Null
    $name = '{0:D19}-{1}.ticket' -f [DateTime]::UtcNow.Ticks, $PID
    $mine = Join-Path $dir $name
    # written to a tmp name first, then renamed: a half-written ticket is never visible under *.ticket
    $tmpT = $mine + '.tmp'
    Write-KdJsonCreateNew -Path $tmpT -Value ([ordered]@{ Pid = $PID; StartTicks = (Get-KdProcStartTicks $PID); Utc = [DateTime]::UtcNow.ToString('o') })
    [IO.File]::Move($tmpT, $mine)
    $deadline = [DateTime]::UtcNow.AddSeconds($WaitSeconds)
    $stolen = @(); $lastHead = $null
    while ($true) {
        $head = $null
        foreach ($f in (Get-ChildItem -LiteralPath $dir -Filter '*.ticket' | Sort-Object Name)) {
            if ($f.FullName -eq $mine) { $head = $f.FullName; break }
            $t = Read-KdJson $f.FullName
            if ($t -and (Test-KdProcAlive ([int]$t.Pid) $t.StartTicks)) { $head = $f.FullName; $lastHead = [int]$t.Pid; break }
            # unreadable/empty ticket younger than 5 s is a writer in progress (foreign v3 writer is atomic, but be safe): not stale
            if (-not $t -and (([DateTime]::UtcNow - $f.LastWriteTimeUtc).TotalSeconds -lt 5)) { $head = $f.FullName; $lastHead = 0; break }
            $stolen += ("stale ticket of pid " + $(if ($t) { $t.Pid } else { '?' }) + " removed: " + $f.Name)
            Remove-Item -LiteralPath $f.FullName -Force -ErrorAction SilentlyContinue
        }
        if ($head -eq $mine) { return @{ Ok = $true; Ticket = $mine; Notes = $stolen; HeldBy = $null } }
        if ([DateTime]::UtcNow -ge $deadline) {
            Remove-Item -LiteralPath $mine -Force -ErrorAction SilentlyContinue
            return @{ Ok = $false; Ticket = $null; Notes = $stolen; HeldBy = $lastHead }
        }
        Start-Sleep -Milliseconds $PollMs
    }
}

function Exit-KdSendQueue {
    param($Handle)
    if ($Handle -and $Handle.Ticket) { Remove-Item -LiteralPath $Handle.Ticket -Force -ErrorAction SilentlyContinue }
}

# ---------------------------------------------------------------- stale block marker (item 3)
function Clear-KdStaleBlock {
    # returns $null when the way is clear, else a message (fresh marker = refuse)
    param([string]$Root, $Status, [int]$StaleSeconds = 60, [switch]$Force)
    $bp = Join-Path $Root 'blocked-request.json'
    if (-not (Test-Path -LiteralPath $bp)) { return $null }
    $b = Read-KdJson $bp
    $why = $null
    if ($Force) { $why = 'cleared by operator (-ClearBlock)' }
    elseif (-not $b) { $why = 'unreadable marker' }
    else {
        $created = ConvertTo-KdUtc $b.CreatedUtc
        if (-not $created) { $why = 'marker without CreatedUtc' }
        elseif (([DateTime]::UtcNow - $created).TotalSeconds -gt $StaleSeconds) { $why = "older than ${StaleSeconds}s" }
        elseif ($b.BootId -and $Status.BootId -and [int]$b.BootId -ne [int]$Status.BootId) { $why = "boot changed ($($b.BootId) -> $($Status.BootId))" }
        elseif ($b.WrapperStartTicks -and $Status.Raw -and $Status.Raw.WrapperStartTicks -and [int64]$b.WrapperStartTicks -ne [int64]$Status.Raw.WrapperStartTicks) { $why = 'wrapper restarted since the marker' }
    }
    if ($why) {
        $dest = $bp + '.' + [DateTime]::Now.ToString('HHmmssfff') + '.done'
        try { Move-Item -LiteralPath $bp -Destination $dest -Force } catch { Remove-Item -LiteralPath $bp -Force -ErrorAction SilentlyContinue }
        return $null
    }
    return "fresh blocked-request.json ($($b.State), request $($b.RequestId)); wait ${StaleSeconds}s, change boot, or use -ClearBlock"
}

# ---------------------------------------------------------------- sender (items 1,4,5,6,7)
# exit codes: 0 ok | 1 rejected/usage | 2 timeout_unknown | 3 g dispatched | 4 wrapper dead/stale
# 5 target running | 6 target not ready | 7 fatal not collected | 8 command error in kd | 9 boot changed
# 10 not consumed (held) | 11 input pending | 12 blocked marker | 13 queue timeout | 14 wait pattern timeout
function New-KdSendResult {
    param([hashtable]$Fields)
    $r = [ordered]@{ RequestId = $null; State = $null; ExitCode = 0; Mode = $null; Consumed = $false; Ack = $null; LogPos = $null; LogPosEnd = $null
        TargetState = $null; BootId = 0; Errors = @(); Warnings = @(); Output = ''; Message = ''; CompletedUtc = $null }
    foreach ($k in $Fields.Keys) { $r[$k] = $Fields[$k] }
    $r.CompletedUtc = [DateTime]::UtcNow.ToString('o')
    return $r
}

function Send-KdOne {
    # one request; the caller already holds the send queue
    param([string]$Root, [string]$Kind, [string]$Command, [bool]$Force, [int]$TimeoutSeconds, [int]$StaleBlockSeconds, [bool]$ClearBlock, [int]$PollMs = 100)
    $inputPath = Join-Path $Root 'in.txt'
    $blockPath = Join-Path $Root 'blocked-request.json'
    $id = [Guid]::NewGuid().ToString('N')
    $ack = "__KD_ACK_$id`_END__"
    $st = Get-KdStatus $Root
    if (-not $st.Alive) { return (New-KdSendResult @{ RequestId = $id; State = $st.Verdict; ExitCode = 4; Message = $st.Message; TargetState = $st.EffectiveState }) }
    $bootId = $st.BootId

    $blockMsg = Clear-KdStaleBlock -Root $Root -Status $st -StaleSeconds $StaleBlockSeconds -Force:$ClearBlock
    if ($blockMsg) { return (New-KdSendResult @{ RequestId = $id; State = 'blocked'; ExitCode = 12; Message = $blockMsg; BootId = $bootId; TargetState = $st.EffectiveState }) }

    # leftover in.txt: stale (older than 20 s) is archived, fresh one is waited for
    if (Test-Path -LiteralPath $inputPath) {
        $age = ([DateTime]::UtcNow - ([IO.FileInfo]$inputPath).LastWriteTimeUtc).TotalSeconds
        if ($age -gt 20) {
            New-Item -ItemType Directory -Path (Join-Path $Root 'requests\stale') -Force | Out-Null
            Move-Item -LiteralPath $inputPath -Destination (Join-Path $Root ('requests\stale\in-' + [DateTime]::UtcNow.ToString('yyyyMMdd-HHmmssfff') + '.txt')) -Force
        } else {
            $dl = [DateTime]::UtcNow.AddSeconds(5)
            while ((Test-Path -LiteralPath $inputPath) -and [DateTime]::UtcNow -lt $dl) { Start-Sleep -Milliseconds 100 }
            if (Test-Path -LiteralPath $inputPath) { return (New-KdSendResult @{ RequestId = $id; State = 'input_pending'; ExitCode = 11; Message = "in.txt is still pending ($([int]$age)s old); wrapper is not consuming (held: state=$($st.EffectiveState))"; BootId = $bootId; TargetState = $st.EffectiveState }) }
        }
    }
    if (Test-Path -LiteralPath (Join-Path $Root 'break')) { return (New-KdSendResult @{ RequestId = $id; State = 'break_pending'; ExitCode = 11; Message = 'a break request file exists'; BootId = $bootId }) }

    # state gate
    $state = $st.EffectiveState
    if (-not $Force) {
        if ($state -eq 'target_fatal' -and -not $st.FatalCollected) {
            $dl = [DateTime]::UtcNow.AddSeconds([Math]::Min($TimeoutSeconds, 150))
            while ([DateTime]::UtcNow -lt $dl) {
                Start-Sleep -Milliseconds 300
                $st = Get-KdStatus $Root
                if (-not $st.Alive -or $st.FatalCollected -or $st.BootId -ne $bootId) { break }
            }
            $state = $st.EffectiveState
            if (-not $st.Alive) { return (New-KdSendResult @{ RequestId = $id; State = $st.Verdict; ExitCode = 4; Message = $st.Message }) }
            if ($st.BootId -ne $bootId) { return (New-KdSendResult @{ RequestId = $id; State = 'boot_changed'; ExitCode = 9; Message = 'target rebooted while waiting for the fatal-error collection'; BootId = $st.BootId }) }
            if (-not $st.FatalCollected) { return (New-KdSendResult @{ RequestId = $id; State = 'fatal_collecting'; ExitCode = 7; Message = 'target_fatal: first-data collection (.bugcheck/!analyze/k) has not finished'; BootId = $bootId; TargetState = $state }) }
        }
        if ($state -eq 'running') { return (New-KdSendResult @{ RequestId = $id; State = 'target_running'; ExitCode = 5; Message = 'target is running (no stop since g): break in first (kd-break), or -Force'; BootId = $bootId; TargetState = $state }) }
        if ($state -ne 'break' -and $state -ne 'target_fatal') { return (New-KdSendResult @{ RequestId = $id; State = 'not_ready'; ExitCode = 6; Message = "target state '$state' does not accept commands (need break); -Force overrides"; BootId = $bootId; TargetState = $state }) }
    }

    $pos = Get-KdLogPos $Root
    $hdr = "#!id=$id" + $(if ($Force) { ' force=1' } else { '' })
    if ($Kind -eq 'continue') { $lines = @($hdr, 'g') }
    else { $lines = @($hdr, $Command, ".echo $ack") }   # ack is a SEPARATE stdin line: survives an error in $Command
    $tmp = Join-Path $Root (".in.$id.tmp")
    [IO.File]::WriteAllText($tmp, (($lines -join "`r`n") + "`r`n"), (New-Object Text.UTF8Encoding($false)))
    try { [IO.File]::Move($tmp, $inputPath) } catch { Remove-Item -LiteralPath $tmp -Force -ErrorAction SilentlyContinue; return (New-KdSendResult @{ RequestId = $id; State = 'input_pending'; ExitCode = 11; Message = 'in.txt appeared during publish'; BootId = $bootId }) }

    $deadline = [DateTime]::UtcNow.AddSeconds($TimeoutSeconds)
    $consumed = $false; $acc = ''; $tok = $pos; $lastChk = [DateTime]::MinValue; $extended = $false
    $consumedDir = Join-Path $Root 'requests\consumed'
    while ($true) {
        do {
            if (-not $consumed -and -not (Test-Path -LiteralPath $inputPath)) { $consumed = $true }
            if ($consumed) {
                # the wrapper purges a stale request on a new boot by renaming it to purged-<ts>-<id>.txt: it was NEVER sent to kd
                if (Test-Path -LiteralPath $consumedDir) {
                    $pf = @(Get-ChildItem -LiteralPath $consumedDir -Filter "purged-*-$id.txt" -ErrorAction SilentlyContinue)
                    if ($pf.Count) { return (New-KdSendResult @{ RequestId = $id; State = 'purged_not_sent'; ExitCode = 15; Consumed = $false; LogPos = $pos; BootId = (Get-KdStatus $Root).BootId; Message = 'target rebooted: the wrapper purged this request, NOTHING was sent to kd (send it again for the new boot)' }) }
                }
                if ($Kind -eq 'continue') {
                    Start-Sleep -Milliseconds 300
                    if (Test-Path -LiteralPath $consumedDir) {
                        $pf = @(Get-ChildItem -LiteralPath $consumedDir -Filter "purged-*-$id.txt" -ErrorAction SilentlyContinue)
                        if ($pf.Count) { return (New-KdSendResult @{ RequestId = $id; State = 'purged_not_sent'; ExitCode = 15; LogPos = $pos; BootId = (Get-KdStatus $Root).BootId; Message = 'target rebooted: g was purged, NOT sent to kd' }) }
                    }
                    $st2 = Get-KdStatus $Root
                    return (New-KdSendResult @{ RequestId = $id; State = 'dispatched_not_completed'; ExitCode = 3; Consumed = $true; LogPos = $pos; LogPosEnd = (Get-KdLogPos $Root); TargetState = $st2.EffectiveState; BootId = $st2.BootId; Message = 'g written to kd; no completion event exists for g (watch status / wait pattern)' })
                }
                $r = Read-KdLogFrom -Root $Root -Token $tok
                $acc += $r.Text; $tok = $r.Token
                if (Test-KdAckInText $acc $ack) {
                    $errs = Get-KdCmdErrors $acc
                    $out = (($acc -split "`r?`n" | Where-Object { $_ -notmatch '^\s*>>>' -and $_ -notmatch [regex]::Escape($ack) }) -join "`n").Trim()
                    if ($out.Length -gt 8000) { $out = $out.Substring(0, 8000) + '...[cut]' }
                    $st2 = Get-KdStatus $Root
                    $code = 0; $state2 = 'acknowledged'
                    if ($errs.Hard.Count) { $code = 8; $state2 = 'command_error' }
                    $msg = ''; if ($code) { $msg = 'kd reported an error; the rest of the command line was skipped by kd' }
                    return (New-KdSendResult @{ RequestId = $id; State = $state2; ExitCode = $code; Consumed = $true; Ack = $ack; LogPos = $pos; LogPosEnd = $tok; TargetState = $st2.EffectiveState; BootId = $st2.BootId; Errors = $errs.Hard; Warnings = $errs.Soft; Output = $out; Message = $msg })
                }
            }
            if (([DateTime]::UtcNow - $lastChk).TotalMilliseconds -ge 500) {
                $lastChk = [DateTime]::UtcNow
                $st2 = Get-KdStatus $Root
                if (-not $st2.Alive) { return (New-KdSendResult @{ RequestId = $id; State = $st2.Verdict; ExitCode = 4; Consumed = $consumed; LogPos = $pos; Message = $st2.Message; BootId = $bootId }) }
                if ($st2.BootId -ne $bootId) {
                    Start-Sleep -Milliseconds 150
                    if ((Test-Path -LiteralPath $consumedDir) -and @(Get-ChildItem -LiteralPath $consumedDir -Filter "purged-*-$id.txt" -ErrorAction SilentlyContinue).Count) { return (New-KdSendResult @{ RequestId = $id; State = 'purged_not_sent'; ExitCode = 15; LogPos = $pos; BootId = $st2.BootId; Message = 'target rebooted: the wrapper purged this request, NOTHING was sent to kd' }) }
                    return (New-KdSendResult @{ RequestId = $id; State = 'boot_changed'; ExitCode = 9; Consumed = $consumed; LogPos = $pos; Message = "target boot changed ($bootId -> $($st2.BootId)) while waiting; request is stale"; BootId = $st2.BootId })
                }
            }
            Start-Sleep -Milliseconds $PollMs
        } while ([DateTime]::UtcNow -lt $deadline)

        if (-not $consumed -and (Test-Path -LiteralPath $inputPath)) {
            # Deadline and the request is still in in.txt. Withdraw it by an ATOMIC rename: if the wrapper claimed it in the
            # meantime the rename fails and the request counts as taken (it WILL be sent) - never answer "nothing was sent" wrongly.
            if ($env:ELISH_KD_TEST_PRE_WITHDRAW_SLEEP_MS) { Start-Sleep -Milliseconds ([int]$env:ELISH_KD_TEST_PRE_WITHDRAW_SLEEP_MS) }
            $wd = Join-Path $Root 'requests\withdrawn'
            New-Item -ItemType Directory -Path $wd -Force | Out-Null
            $won = $false
            for ($i = 0; $i -lt 8; $i++) {
                if (-not (Test-Path -LiteralPath $inputPath)) { break }
                try { Move-Item -LiteralPath $inputPath -Destination (Join-Path $wd "$id.txt") -ErrorAction Stop; $won = $true; break } catch { Start-Sleep -Milliseconds 60 }
            }
            if ($won) {
                $st3 = Get-KdStatus $Root
                return (New-KdSendResult @{ RequestId = $id; State = 'not_consumed'; ExitCode = 10; LogPos = $pos; BootId = $bootId; TargetState = $st3.EffectiveState; Message = "wrapper held the request (state=$($st3.EffectiveState)); request withdrawn atomically, nothing was sent to kd" })
            }
            # lost the race: the wrapper owns the request now; keep waiting for its ack (once, 10 s)
            $consumed = $true
            if (-not $extended) { $extended = $true; $deadline = [DateTime]::UtcNow.AddSeconds(10); continue }
        }
        break
    }
    $stateT = 'timeout_unknown'; if ($Kind -eq 'continue') { $stateT = 'timeout_dispatch_unknown' }
    $wt = 0; if ($st.Raw -and $st.Raw.WrapperStartTicks) { $wt = [int64]$st.Raw.WrapperStartTicks }
    $block = [ordered]@{ RequestId = $id; State = $stateT; CreatedUtc = [DateTime]::UtcNow.ToString('o'); SenderPid = $PID; BootId = $bootId
        WrapperStartTicks = $wt; LogPos = $pos
        Recovery = 'auto-cleared after 60s / boot change / wrapper restart; or kd-send -ClearBlock' }
    if (-not (Test-Path -LiteralPath $blockPath)) { Write-KdJsonCreateNew -Path $blockPath -Value $block }
    return (New-KdSendResult @{ RequestId = $id; State = $stateT; ExitCode = 2; Consumed = $true; LogPos = $pos; LogPosEnd = $tok; BootId = $bootId; Message = 'request consumed but no ack seen: kd busy or command lost' })
}

function Invoke-KdSend {
    [CmdletBinding()]
    param(
        [string]$KdDir = '', [string]$Command = '',
        [ValidateSet('Stay', 'ContinueAfter', 'ContinueIfBroken')][string]$Mode = 'Stay',
        [switch]$Continue, [switch]$Force, [switch]$NoNormalize, [switch]$AllowDanger, [switch]$ClearBlock,
        [int]$TimeoutSeconds = 30, [int]$LockWaitSeconds = 60, [int]$StaleBlockSeconds = 60,
        [string]$WaitFor = '', [int]$WaitTimeoutSeconds = 30
    )
    $root = Resolve-KdRoot $KdDir
    if (-not (Test-Path -LiteralPath $root -PathType Container)) { return (New-KdSendResult @{ State = 'rejected'; ExitCode = 1; Message = "KD directory does not exist: $root" }) }
    $isG = $Continue.IsPresent
    $cmd = $Command; $warn = @()
    if (-not $isG -and $Mode -ne 'ContinueIfBroken') {
        $chk = Test-KdCommandLine -Line $Command -Normalize:(-not $NoNormalize) -AllowDanger:$AllowDanger
        if (-not $chk.Ok) { return (New-KdSendResult @{ State = 'rejected'; ExitCode = 1; Mode = $Mode; Errors = $chk.Errors; Message = 'command rejected before sending' }) }
        $cmd = $chk.Command; $warn = $chk.Warnings
    }
    if ($Continue -and $Command -and $Command.Trim() -cne 'g') { return (New-KdSendResult @{ State = 'rejected'; ExitCode = 1; Message = '-Continue sends exactly g' }) }
    $st0 = Get-KdStatus $root
    if (-not $st0.Alive) { return (New-KdSendResult @{ State = $st0.Verdict; ExitCode = 4; Mode = $Mode; Message = $st0.Message; TargetState = $st0.EffectiveState }) }

    $q = Enter-KdSendQueue -Root $root -WaitSeconds $LockWaitSeconds
    if (-not $q.Ok) { return (New-KdSendResult @{ State = 'queue_timeout'; ExitCode = 13; Mode = $Mode; Warnings = $q.Notes; Message = "another sender holds the queue (pid $($q.HeldBy)) longer than ${LockWaitSeconds}s" }) }
    try {
        $waitTok = Get-KdLogPos $root
        if ($Mode -eq 'ContinueIfBroken' -or $isG) {
            if ($Mode -eq 'ContinueIfBroken') {
                $st = Get-KdStatus $root
                if ($st.EffectiveState -ne 'break') {
                    return (New-KdSendResult @{ State = 'not_in_break'; ExitCode = 0; Mode = $Mode; TargetState = $st.EffectiveState; BootId = $st.BootId; Warnings = $q.Notes; Message = "target is '$($st.EffectiveState)', not in break: g not sent (guarded continue)" })
                }
            }
            $res = Send-KdOne -Root $root -Kind 'continue' -Command 'g' -Force $Force.IsPresent -TimeoutSeconds $TimeoutSeconds -StaleBlockSeconds $StaleBlockSeconds -ClearBlock $ClearBlock.IsPresent
            $res.Mode = $Mode; $res.Warnings = @($res.Warnings) + $q.Notes
            if ($Mode -eq 'ContinueIfBroken' -and $res.ExitCode -eq 3) { $res.ExitCode = 0 }
        } else {
            $res = Send-KdOne -Root $root -Kind 'ordinary' -Command $cmd -Force $Force.IsPresent -TimeoutSeconds $TimeoutSeconds -StaleBlockSeconds $StaleBlockSeconds -ClearBlock $ClearBlock.IsPresent
            $res.Mode = $Mode; $res.Warnings = @($res.Warnings) + $warn + $q.Notes
            if ($Mode -eq 'ContinueAfter') {
                if ($res.ExitCode -eq 0) {
                    $g = Send-KdOne -Root $root -Kind 'continue' -Command 'g' -Force $Force.IsPresent -TimeoutSeconds $TimeoutSeconds -StaleBlockSeconds $StaleBlockSeconds -ClearBlock $ClearBlock.IsPresent
                    $res.Continue = $g
                    if ($g.ExitCode -eq 3) { $res.State = 'acknowledged_continued'; $res.ExitCode = 0; $res.TargetState = $g.TargetState; $res.LogPosEnd = $g.LogPosEnd } else { $res.ExitCode = $g.ExitCode; $res.State = 'continue_failed'; $res.Message = $g.Message }
                } else { $res.Warnings = @($res.Warnings) + 'command failed: g NOT sent, target stays in break' }
            } elseif ($res.ExitCode -eq 0) {
                $res.Warnings = @($res.Warnings) + 'TARGET HELD IN BREAK: send g (-Continue) or use -Mode ContinueAfter'
            }
        }
        if ($WaitFor -and ($res.ExitCode -eq 0 -or $res.ExitCode -eq 3)) {
            $from = $res.LogPos; if (-not $from) { $from = $waitTok }
            $w = Wait-KdLog -Root $root -Pattern $WaitFor -Token $from -TimeoutSeconds $WaitTimeoutSeconds
            $res.WaitFound = $w.Found; $res.WaitMatch = $w.Match
            if (-not $w.Found) { $res.ExitCode = 14; $res.State = 'wait_timeout'; $res.Message = "pattern not seen after the send offset within ${WaitTimeoutSeconds}s" }
        }
        return $res
    } finally { Exit-KdSendQueue $q }
}

# ---------------------------------------------------------------- break-in client (item 3)
# exit codes: 0 ok / already_break | 4 wrapper dead | 20 nak_break_failed | 21 no target | 22 kd dead | 23 timeout | 11 request pending
function Invoke-KdBreakRequest {
    param([string]$KdDir = '', [int]$TimeoutSeconds = 90)
    $root = Resolve-KdRoot $KdDir
    $st = Get-KdStatus $root
    if (-not $st.Alive) { return [ordered]@{ Code = 'wrapper_dead'; ExitCode = 4; Message = $st.Message } }
    if ($st.EffectiveState -eq 'break' -or $st.EffectiveState -eq 'target_fatal') { return [ordered]@{ Code = 'already_break'; ExitCode = 0; Message = "target already stopped ($($st.EffectiveState))"; BreakSeconds = $st.BreakSeconds } }
    $bp = Join-Path $root 'break'
    if (Test-Path -LiteralPath $bp) {
        if (([DateTime]::UtcNow - ([IO.FileInfo]$bp).LastWriteTimeUtc).TotalSeconds -gt 60) { Remove-Item -LiteralPath $bp -Force -ErrorAction SilentlyContinue }
        else { return [ordered]@{ Code = 'break_pending'; ExitCode = 11; Message = 'a break request is already pending' } }
    }
    $id = [Guid]::NewGuid().ToString('N')
    $resPath = Join-Path $root 'break-result.json'
    Write-KdJsonCreateNew -Path $bp -Value ([ordered]@{ RequestId = $id; Utc = [DateTime]::UtcNow.ToString('o') })
    $deadline = [DateTime]::UtcNow.AddSeconds($TimeoutSeconds)
    while ([DateTime]::UtcNow -lt $deadline) {
        $r = Read-KdJson $resPath
        if ($r -and [string]$r.RequestId -eq $id) {
            $map = @{ ok = 0; already_break = 0; nak_break_failed = 20; no_target = 21; kd_dead = 22 }
            $ec = 20; if ($map.ContainsKey([string]$r.Code)) { $ec = $map[[string]$r.Code] }
            return [ordered]@{ Code = [string]$r.Code; ExitCode = $ec; Attempts = $r.Attempts; Method = $r.Method; Evidence = $r.Evidence; Message = $r.Message; RequestId = $id }
        }
        if (-not (Get-KdStatus $root).Alive) { return [ordered]@{ Code = 'wrapper_dead'; ExitCode = 4; Message = 'wrapper died during break-in'; RequestId = $id } }
        Start-Sleep -Milliseconds 200
    }
    Remove-Item -LiteralPath $bp -Force -ErrorAction SilentlyContinue
    return [ordered]@{ Code = 'timeout'; ExitCode = 23; Message = "no break-result.json within ${TimeoutSeconds}s"; RequestId = $id }
}

function Test-KdWrapperMutex {
    # a live kdwrap v3 for this kd dir holds the named mutex (independent of the freshness of status.json)
    param([string]$Root)
    $Root = Resolve-KdRoot $Root
    $name = 'Global\elish-kdwrap-v3-' + ($Root.ToLowerInvariant() -replace '[^a-z0-9]', '_')
    $m = $null
    try { if ([Threading.Mutex]::TryOpenExisting($name, [ref]$m)) { $m.Dispose(); return $true } } catch {}
    return $false
}
