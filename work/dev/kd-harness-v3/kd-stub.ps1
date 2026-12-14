# kd-stub.ps1 v3.1: scenario-driven emulator of kd.exe for offline tests (NOT a real debugger).
# Output model taken from real logs: the prompt "N: kd> " is printed WITHOUT a newline when kd waits for input, so the
# next output line is glued to it ("7: kd> Breakpoint 1 hit", "6: kd> Unload module ..."). While the target runs the stale
# prompt stays at the end of the stream and glues to the first line the target prints.
# Reproduces: initial stop (DebugService2/brk), Breakpoint N hit, Break instruction exception, sxe-style stops WITHOUT a
# "Breakpoint hit" line, stops whose last output is a bare prompt, *** Fatal System Error, lost link + "Waiting to reconnect",
# reboot with a new Kernel base, response delays, process death, Syntax error / Bad register error.
# Control: one file per command in <ELISH_STUB_DIR>\stub-ctl.d\<utc ticks>-<n>.cmd (written tmp+rename by the test):
#   connect                              only the connect banner (kd state 'connected', no stop)
#   autog <n> <tag> [hit|nohit]          n hits of a breakpoint with an auto-continue command (output only, no prompt, target keeps running)
#   boot <kernelBaseHex16> <uptimeSec>   connect banner + initial stop (target stopped)
#   bphit <n>                            "Breakpoint n hit" stop
#   sxestop <module>                     sxe ld/ud style stop: "Unload module" + "module+0x..:" + instruction line, NO Breakpoint hit
#   weirdstop                            a non-recognisable stop message, then ONLY a bare prompt (no newline)
#   fatal | lost | die [code] | run | delay <ms> | nobreak <0|1> | breakafter <n> | cpu <n> | promptstyle <num|bare> | print <text>
# Env: ELISH_STUB_QUIET=1 -> no startup banner (wrapper state stays "starting").
# Break-in: file <ELISH_STUB_DIR>\stub-ctrlc (created by stub-break.ps1) = Ctrl+C arriving while running.
# Commands p/t/pa/ta: "p" runs the target (long step over a call, state running), "t" completes a step.
# Every stdin line actually processed is appended to stub-received.txt.
# ASCII-only file.
$dir = $env:ELISH_STUB_DIR
if (-not $dir) { $dir = (Get-Location).Path }
$ctlDir = Join-Path $dir 'stub-ctl.d'      # spool: one file per control command (name = UTC ticks), written tmp+rename by the test: no shared file, no partial lines
New-Item -ItemType Directory -Path $ctlDir -Force | Out-Null
$startTicks = [DateTime]::UtcNow.Ticks
$ctrlc = Join-Path $dir 'stub-ctrlc'
$recv = Join-Path $dir 'stub-received.txt'
$state = 'disc'          # disc | stopped | running
$cpu = 4; $delayMs = 0; $nobreak = $false; $breakAfter = 0; $breakTry = 0; $bare = $false
$bps = New-Object Collections.Generic.List[string]
$bt = [char]96

function Emit([string]$s) { [Console]::Out.WriteLine($s); [Console]::Out.Flush() }
function Prompt {
    if ($script:bare) { [Console]::Out.Write('kd> ') } else { [Console]::Out.Write([string]$script:cpu + ': kd> ') }
    [Console]::Out.Flush()
}
function Fmt([string]$hex16) { return ('0x' + $hex16.Substring(0, 8) + $bt + $hex16.Substring(8)) }
function ErrLine([string]$kind, [string]$whole) { Emit ('           ^ ' + $kind + ' error in ' + [char]39 + $whole + [char]39) }

function Do-Banner {
    if ($env:ELISH_STUB_QUIET -eq '1') { return }
    Emit 'Microsoft (R) Windows Debugger Version 10.0.26100.1 AMD64'
    Emit 'Using NET for debugging'
    Emit 'Opened WinSock 2.0'
    Emit 'Kernel Debug Target Status: [no_debuggee]; Retries: [0] times in last [7] seconds.'
    Emit 'Waiting to reconnect...'
}

function Do-Boot([string]$base, [string]$up) {
    if (-not $base) { $base = 'fffff80407c00000' }
    $secs = 5; if ($up) { $secs = [int]$up }
    $h = [int]($secs / 3600); $m = [int](($secs % 3600) / 60); $s = $secs % 60
    Emit 'Connected to target 169.254.51.95 on port 50005 on local IP 169.254.2.3.'
    Emit 'Connected to Windows 10 26100 ARM 64-bit (AArch64) target at (Mon Nov  9 18:21:27.382 2026 (UTC + 4:00)), ptr64 TRUE'
    Emit 'Kernel Debugger connection established.'
    Emit ('Kernel base = ' + (Fmt $base) + ' PsLoadedModuleList = ' + (Fmt 'fffff804089682c0'))
    Emit ('System Uptime: 0 days {0}:{1:D2}:{2:D2}.857' -f $h, $m, $s)
    Emit 'Break instruction exception - code 80000003 (first chance)'
    Emit 'nt!DebugService2+0x8:'
    Emit ('fffff804' + $bt + '07e01370 d43e0000 brk         #0xF000')
    $script:state = 'stopped'; $script:bps.Clear(); Prompt
}

function Handle-Part([string]$p, [string]$whole) {
    # returns $false when the rest of the line must be dropped (error or resume), $true otherwise
    $p = $p.Trim()
    if (-not $p) { return $true }
    if ($p -match '^(g|gh|gn|gu)(\s|$)') { $script:state = 'running'; return $false }
    if ($p -match '^(p|pa)(\s|$)') { $script:state = 'running'; return $false }          # step that does not return yet
    if ($p -match '^(t|ta)(\s|$)') { Emit 'step done'; return $true }                  # step that returned, output NOT a recognisable stop
    if ($p -match '^badcmd') { ErrLine 'Syntax' $whole; return $false }
    if ($p -match '^r\s+(.+)$') {
        $body = $Matches[1]
        if ($body -notmatch '[,=]' -and $body -match '\S\s+\S') { ErrLine 'Syntax' $whole; return $false }
        $outl = @()
        foreach ($t in ($body -split '[\s,]+' | Where-Object { $_ })) {
            if ($t -match '^x(29|30)$') { ErrLine 'Bad register' $whole; return $false }
            $outl += ($t + '=0000000000000000')
        }
        Emit ($outl -join ' '); return $true
    }
    if ($p -match '^r$') { Emit 'x0=0000000000000001   x1=00000000ffffffff'; return $true }
    if ($p -match '^\.echo\s+(.*)$') { Emit $Matches[1]; return $true }
    if ($p -match '^\.bugcheck') { Emit 'Bugcheck code 00000109'; Emit 'Arguments a3a039d89fdc2e4a b3b72bdf4e1a6c4b 0000000000000000 0000000000000011'; return $true }
    if ($p -match '^!analyze') { Emit '*** Bugcheck Analysis ***'; Emit 'CRITICAL_STRUCTURE_CORRUPTION (109)'; Emit 'STACK_TEXT: stub'; return $true }
    if ($p -match '^kb?(\s|$)') { Emit ' # RetAddr               : Args to Child                                                           : Call Site'; Emit ('00 fffff804' + $bt + '0235c368 : 0 0 0 0 : nt!DbgBreakPoint'); return $true }
    if ($p -match '^(bp|bu|ba)\s+(.+)$') { $script:bps.Add($Matches[2]); return $true }
    if ($p -match '^bc') { $script:bps.Clear(); return $true }
    if ($p -match '^bl') {
        $i = 0; foreach ($b in $script:bps) { Emit ((' {0} e fffff804' -f $i) + $bt + ('07e540b0     0001 (0001) {0}' -f $b)); $i++ }
        return $true
    }
    return $true
}

function Append-Line([string]$path, [string]$text) {
    for ($i = 0; $i -lt 50; $i++) {
        try {
            $fs = [IO.File]::Open($path, [IO.FileMode]::Append, [IO.FileAccess]::Write, ([IO.FileShare]::ReadWrite -bor [IO.FileShare]::Delete))
            try { $b = (New-Object Text.UTF8Encoding($false)).GetBytes($text + "`r`n"); $fs.Write($b, 0, $b.Length) } finally { $fs.Dispose() }
            return
        } catch { Start-Sleep -Milliseconds 20 }
    }
}

function Handle-Line([string]$l) {
    Append-Line $recv $l
    if ($delayMs -gt 0) { Start-Sleep -Milliseconds $delayMs }
    if ($l -match '^(bp|bu|ba)\s+(.+)$') { $script:bps.Add($Matches[2]); if ($script:state -eq 'stopped') { Prompt }; return }   # a breakpoint line with a quoted command is one command (its ';' belong to the string)
    foreach ($p in ($l -split ';')) { if (-not (Handle-Part $p $l)) { break } }
    if ($script:state -eq 'stopped') { Prompt }
}

function Do-Ctl([string]$line) {
    $a = $line.Trim() -split '\s+', 2
    $arg = ''; if ($a.Count -gt 1) { $arg = $a[1] }
    switch ($a[0]) {
        'boot' { $x = $arg -split '\s+'; Do-Boot $x[0] $(if ($x.Count -gt 1) { $x[1] } else { '' }) }
        'bphit' {
            Emit ('Breakpoint ' + $arg + ' hit'); Emit 'nt!IoInvalidateDeviceState:'; Emit ('fffff804' + $bt + '07e540b0 d503237f pacibsp'); $script:state = 'stopped'; Prompt
        }
        'sxestop' {
            $mod = $arg; if (-not $mod) { $mod = 'qcdxkm8250' }
            Emit ('Unload module monitor.sys at fffff804' + $bt + '06770000'); Emit ($mod + '+0x1335f0:'); Emit ('fffff804' + $bt + '0a3135f0 d503237f pacibsp'); $script:state = 'stopped'; Prompt
        }
        'connect' {
            Emit 'Connected to target 169.254.51.95 on port 50005 on local IP 169.254.2.3.'; Emit 'Kernel Debugger connection established.'; $script:state = 'running'
        }
        'autog' {
            # breakpoint with an auto-continue command: prints its output and resumes by itself, NO prompt follows
            $x = $arg -split '\s+'; $n = [int]$x[0]; $tag = $x[1]; $hit = ($x.Count -gt 2 -and $x[2] -eq 'hit')
            for ($i = 1; $i -le $n; $i++) { if ($hit) { Emit 'Breakpoint 0 hit' }; Emit ('[' + $tag + '-' + $i + ']'); Emit 'w0=00000002' }
        }
        'weirdstop' { Emit 'Target stopped for an unrecognised reason (no event line, no symbol line)'; $script:state = 'stopped'; Prompt }
        'fatal' {
            Emit ''; Emit '*** Fatal System Error: 0x00000109'; Emit '                       (0xA3A039D89FDC2E4A,0xB3B72BDF4E1A6C4B,0x0000000000000000,0x0000000000000011)'
            Emit 'Break instruction exception - code 80000003 (first chance)'; Emit ''; Emit 'A fatal system error has occurred.'
            Emit 'Debugger entered on first try; Bugcheck callbacks have not been invoked.'; Emit 'nt!DbgBreakPoint:'; Emit ('fffff801' + $bt + '53a01370 d43e0000 brk         #0xF000')
            $script:state = 'stopped'; Prompt
        }
        'lost' { Emit 'Kernel Debug Target Status: [no_debuggee]; Retries: [0] times in last [7] seconds.'; Emit 'Waiting to reconnect...'; $script:state = 'disc' }
        'die' { $c = 0; if ($arg) { $c = [int]$arg }; [Environment]::Exit($c) }
        'run' { $script:state = 'running' }
        'delay' { $script:delayMs = [int]$arg }
        'nobreak' { $script:nobreak = ($arg -eq '1') }
        'breakafter' { $script:breakAfter = [int]$arg; $script:breakTry = 0 }
        'cpu' { $script:cpu = [int]$arg }
        'promptstyle' { $script:bare = ($arg -eq 'bare') }
        'print' { Emit $arg; if ($script:state -eq 'stopped') { Prompt } }   # a stopped kd shows its prompt again after any output
    }
}

Do-Banner
$sr = New-Object IO.StreamReader([Console]::OpenStandardInput(), (New-Object Text.UTF8Encoding($false)))
$task = $sr.ReadLineAsync()
while ($true) {
    # control spool
    foreach ($cf in @(Get-ChildItem -LiteralPath $ctlDir -Filter '*.cmd' -ErrorAction SilentlyContinue | Sort-Object Name)) {
        $tk = 0; if ($cf.Name -match '^(\d+)-') { $tk = [int64]$Matches[1] }
        $cl = $null; try { $cl = [IO.File]::ReadAllText($cf.FullName) } catch { continue }
        Remove-Item -LiteralPath $cf.FullName -Force -ErrorAction SilentlyContinue
        if ($tk -ge $startTicks -and $cl.Trim()) { Do-Ctl $cl.Trim() }   # commands older than this stub instance are history
    }
    # Ctrl+C
    if (Test-Path -LiteralPath $ctrlc) {
        Remove-Item -LiteralPath $ctrlc -Force -ErrorAction SilentlyContinue
        if ($state -eq 'running') {
            $breakTry++
            $obey = (-not $nobreak) -and ($breakAfter -le 0 -or $breakTry -ge $breakAfter)
            if ($obey) {
                Emit 'Break instruction exception - code 80000003 (first chance)'
                Emit 'nt!DbgBreakPoint:'; Emit ('fffff801' + $bt + '53a01370 d43e0000 brk         #0xF000')
                $state = 'stopped'; $breakTry = 0; Prompt
            }
        }
    }
    # stdin is consumed only while the target is stopped (as real kd: buffered otherwise)
    if ($state -eq 'stopped' -and $task.IsCompleted) {
        $line = $task.Result
        if ($null -eq $line) { break }
        $t = $line.Trim()
        if ($t) { Handle-Line $t }
        $task = $sr.ReadLineAsync()
    }
    Start-Sleep -Milliseconds 40
}
