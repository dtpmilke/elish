# kd-stub.ps1 v3: scenario-driven emulator of kd.exe for offline tests (NOT a real debugger).
# Reproduces formats seen in real logs: initial stop (DebugService2/brk), "N: kd> " prompts glued to the first output line,
# "Breakpoint N hit", "Break instruction exception", "*** Fatal System Error", lost link + "Waiting to reconnect",
# reboot with a new Kernel base, response delays, process death, "Syntax error" / "Bad register error".
# Control: append lines to <ELISH_STUB_DIR>\stub-ctl.txt :
#   boot <kernelBaseHex16> <uptimeSec>   connect banner + initial stop (target stopped)
#   bphit <n>                            "Breakpoint n hit" stop
#   fatal                                *** Fatal System Error + break instruction + bugcheck stop
#   lost                                 link lost: no_debuggee + Waiting to reconnect (stdin ignored)
#   die [code]                           kd process exits
#   run                                  force running state
#   delay <ms> | nobreak <0|1> | breakafter <n> | cpu <n> | print <text>
# Break-in: file <ELISH_STUB_DIR>\stub-ctrlc (created by stub-break.ps1) = Ctrl+C arriving while running.
# Every stdin line actually processed is appended to stub-received.txt.
# ASCII-only file.
$dir = $env:ELISH_STUB_DIR
if (-not $dir) { $dir = (Get-Location).Path }
$ctl = Join-Path $dir 'stub-ctl.txt'
$ctrlc = Join-Path $dir 'stub-ctrlc'
$recv = Join-Path $dir 'stub-received.txt'
$state = 'disc'          # disc | stopped | running
$cpu = 4; $delayMs = 0; $nobreak = $false; $breakAfter = 0; $breakTry = 0; $ghost = $false
$bps = New-Object Collections.Generic.List[string]
$ctlPos = 0
if (Test-Path -LiteralPath $ctl) { $ctlPos = ([IO.File]::ReadAllText($ctl)).Length }   # skip history of an earlier stub instance

function Emit([string]$s) { [Console]::Out.WriteLine($s); [Console]::Out.Flush() }
# first output line of a command carries the prompt, as in real kd pipe output ("\n7: kd> text")
function Say([string[]]$lines) {
    $first = $true
    foreach ($l in $lines) {
        if ($first) { Emit ''; Emit ([string]$cpu + ': kd> ' + $l); $first = $false } else { Emit $l }
    }
}
function Raw([string]$s) {
    if ($ghost) { Emit ([string]$cpu + ': kd> ' + $s); $script:ghost = $false } else { Emit $s }
}
function Fmt([string]$hex16) { return ('0x' + $hex16.Substring(0, 8) + [char]96 + $hex16.Substring(8)) }

function Do-Banner {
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
    Emit ('fffff804' + [char]96 + '07e01370 d43e0000 brk         #0xF000')
    $script:state = 'stopped'; $script:ghost = $false; $script:bps.Clear()
}

function Handle-Part([string]$p, [string]$whole) {
    # returns $false when the rest of the line must be dropped (error), $true otherwise
    $p = $p.Trim()
    if (-not $p) { return $true }
    if ($p -match '^(g|gh|gn|gu)(\s|$)') { $script:state = 'running'; $script:ghost = $true; return $false }
    if ($p -match '^badcmd') { Emit ''; Emit ([string]$cpu + ': kd>            ^ Syntax error in ' + [char]39 + $whole + [char]39); return $false }
    if ($p -match '^r\s+(.+)$') {
        $body = $Matches[1]
        if ($body -notmatch '[,=]' -and $body -match '\S\s+\S') { Emit ''; Emit ([string]$cpu + ': kd>            ^ Syntax error in ' + [char]39 + $whole + [char]39); return $false }
        $outl = @()
        foreach ($t in ($body -split '[\s,]+' | Where-Object { $_ })) {
            if ($t -match '^x(29|30)$') { Emit ''; Emit ([string]$cpu + ': kd>            ^ Bad register error in ' + [char]39 + $whole + [char]39); return $false }
            $outl += ($t + '=0000000000000000')
        }
        Say @($outl -join ' '); return $true
    }
    if ($p -match '^r$') { Say @('x0=0000000000000001   x1=00000000ffffffff'); return $true }
    if ($p -match '^\.echo\s+(.*)$') { Say @($Matches[1]); return $true }
    if ($p -match '^\.bugcheck') { Say @('Bugcheck code 00000109', 'Arguments a3a039d89fdc2e4a b3b72bdf4e1a6c4b 0000000000000000 0000000000000011'); return $true }
    if ($p -match '^!analyze') { Say @('*** Bugcheck Analysis ***', 'CRITICAL_STRUCTURE_CORRUPTION (109)', 'STACK_TEXT: stub'); return $true }
    if ($p -match '^kb?(\s|$)') { Say @(' # RetAddr               : Args to Child                                                           : Call Site', ('00 fffff804' + [char]96 + '0235c368 : 0 0 0 0 : nt!DbgBreakPoint')); return $true }
    if ($p -match '^(bp|bu|ba)\s+(.+)$') { $script:bps.Add($Matches[2]); return $true }
    if ($p -match '^bc') { $script:bps.Clear(); return $true }
    if ($p -match '^bl') {
        $rows = @(); $i = 0; foreach ($b in $script:bps) { $rows += (' {0} e fffff804' -f $i) + [char]96 + ('07e540b0     0001 (0001) {0}' -f $b); $i++ }
        if ($rows.Count) { Say $rows } ; return $true
    }
    return $true
}

function Handle-Line([string]$l) {
    Add-Content -LiteralPath $recv -Value $l
    if ($delayMs -gt 0) { Start-Sleep -Milliseconds $delayMs }
    foreach ($p in ($l -split ';')) { if (-not (Handle-Part $p $l)) { break } }
}

function Do-Ctl([string]$line) {
    $a = $line.Trim() -split '\s+', 2
    $arg = ''; if ($a.Count -gt 1) { $arg = $a[1] }
    switch ($a[0]) {
        'boot' { $x = $arg -split '\s+'; Do-Boot $x[0] $(if ($x.Count -gt 1) { $x[1] } else { '' }) }
        'bphit' {
            Emit ([string]$cpu + ': kd> Breakpoint ' + $arg + ' hit'); Emit 'nt!IoInvalidateDeviceState:'; Emit ('fffff804' + [char]96 + '07e540b0 d503237f pacibsp'); $script:state = 'stopped'; $script:ghost = $false
        }
        'fatal' {
            Emit ''; Emit '*** Fatal System Error: 0x00000109'; Emit '                       (0xA3A039D89FDC2E4A,0xB3B72BDF4E1A6C4B,0x0000000000000000,0x0000000000000011)'
            Emit 'Break instruction exception - code 80000003 (first chance)'; Emit ''; Emit 'A fatal system error has occurred.'
            Emit 'Debugger entered on first try; Bugcheck callbacks have not been invoked.'; Emit 'nt!DbgBreakPoint:'; Emit ('fffff801' + [char]96 + '53a01370 d43e0000 brk         #0xF000')
            $script:state = 'stopped'; $script:ghost = $false
        }
        'lost' { Emit 'Kernel Debug Target Status: [no_debuggee]; Retries: [0] times in last [7] seconds.'; Emit 'Waiting to reconnect...'; $script:state = 'disc' }
        'die' { $c = 0; if ($arg) { $c = [int]$arg }; [Environment]::Exit($c) }
        'run' { $script:state = 'running'; $script:ghost = $true }
        'delay' { $script:delayMs = [int]$arg }
        'nobreak' { $script:nobreak = ($arg -eq '1') }
        'breakafter' { $script:breakAfter = [int]$arg; $script:breakTry = 0 }
        'cpu' { $script:cpu = [int]$arg }
        'print' { Raw $arg }
    }
}

Do-Banner
$sr = New-Object IO.StreamReader([Console]::OpenStandardInput(), (New-Object Text.UTF8Encoding($false)))
$task = $sr.ReadLineAsync()
while ($true) {
    # control file
    if (Test-Path -LiteralPath $ctl) {
        try {
            $fs = [IO.File]::Open($ctl, [IO.FileMode]::Open, [IO.FileAccess]::Read, ([IO.FileShare]::ReadWrite -bor [IO.FileShare]::Delete))
            try { $r = New-Object IO.StreamReader($fs); $all = $r.ReadToEnd() } finally { $fs.Dispose() }
            if ($all.Length -gt $ctlPos) {
                $new = $all.Substring($ctlPos); $ctlPos = $all.Length
                foreach ($cl in ($new -split "`r?`n")) { if ($cl.Trim()) { Do-Ctl $cl } }
            }
        } catch {}
    }
    # Ctrl+C
    if (Test-Path -LiteralPath $ctrlc) {
        Remove-Item -LiteralPath $ctrlc -Force -ErrorAction SilentlyContinue
        if ($state -eq 'running') {
            $breakTry++
            $obey = (-not $nobreak) -and ($breakAfter -le 0 -or $breakTry -ge $breakAfter)
            if ($obey) {
                Raw 'Break instruction exception - code 80000003 (first chance)'
                Emit 'nt!DbgBreakPoint:'; Emit ('fffff801' + [char]96 + '53a01370 d43e0000 brk         #0xF000')
                $state = 'stopped'; $ghost = $false; $breakTry = 0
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
