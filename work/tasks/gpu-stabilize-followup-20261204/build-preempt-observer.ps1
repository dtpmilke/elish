param(
    [ValidatePattern('^qcdxkm8250(?:_p2j)?$')][string]$Module = 'qcdxkm8250',
    [switch]$IncludeProgress,
    [ValidatePattern('^[a-z0-9-]{1,32}$')][string]$QdiRunTag,
    [switch]$IncludeWrappedRing,
    [switch]$HoldForSave
)
$ErrorActionPreference = 'Stop'
if ($HoldForSave -and (!$IncludeProgress -or !$IncludeWrappedRing -or $QdiRunTag -notmatch '^dwm-save-[a-z0-9-]+$')) {
    throw 'SAVE hold requires a dedicated QDI run with wrapped ring coverage'
}

function New-Guard([string[]]$Checks, [string]$Success, [string]$Failure = '') {
    $result = $Success
    for ($i = $Checks.Count - 1; $i -ge 0; $i--) {
        $result = '.if (' + $Checks[$i] + ') { ' + $result + ' }'
        if ($Failure) { $result += ' .else { ' + $Failure + ' }' }
    }
    return $result
}

$device = '@x20'
$progress = "poi($device+0x12c8)"
$fences = "poi($device+0x298)"
$ring = "poi($device+0x12d8)"
$wptr = "dwo($progress+8)"
$tail = "$ring+($wptr-0x100)*4"
$progressRead = ''
$output = 'observe-preempt.kd'
if ($IncludeProgress) {
    $progressRead = "dd $fences+0x18 L1; dd $fences+0x30 L1; "
    $output = 'observe-preempt-progress.kd'
}
$qdiRead = ''
$scratchInit = ''
if ($QdiRunTag) {
    if (!$IncludeProgress) { throw 'QDI requires the progress snapshot' }
    $output = 'observe-preempt-qdi.kd'
    $ringOutput = Join-Path $PSScriptRoot "kd-$QdiRunTag/qdi-ring.bin"
    if ($ringOutput -notmatch '^[A-Za-z]:[\\/][A-Za-z0-9_\\/.-]+$' -or (Test-Path -LiteralPath $ringOutput)) {
        throw 'QDI output path is unsafe or already present'
    }
    # KD consumes backslashes inside a quoted breakpoint command.
    $ringOutput = $ringOutput.Replace('\', '/')
    $qdiBase = "poi($Module+0x1c6be8)"
    $qdiRead = New-Guard @(
        '@$t17==0', ('$vvalid(' + $Module + '+0x1c6bb0,0x60) != 0'),
        "(poi($Module+0x1c6bb0)&0x0020000000000000)!=0", "dwo($Module+0x1c6bf4)==0x4000", "dwo($Module+0x1c6c00)==0x8000",
        "($qdiBase&0xffff000000000000)==0xffff000000000000", "($qdiBase&7)==0",
        ('$vvalid(' + $qdiBase + ',0x8000) != 0')
    ) ('.echo [ELISH-P2J-QDI-RING-BEGIN]; ' + "dd $Module+0x1c6be0 L1; " +
        ".writemem $ringOutput $qdiBase L8000; .echo [ELISH-P2J-QDI-RING-END]; " + 'r @$t17=1')
    $qdiRead = "; $qdiRead"
    $scratchInit = 'r @$t17=0; '
}

$ringRead = New-Guard @(
    "$wptr>=0x100", "($ring&7)==0", "($ring&0xffff000000000000)==0xffff000000000000",
    ('$vvalid(' + $tail + ',0x400) != 0')
) ".echo [ELISH-P2J-PREEMPT-RING-BEGIN]; dd $tail L100; .echo [ELISH-P2J-PREEMPT-RING-END]" '.echo [ELISH-P2J-PREEMPT-RING-UNAVAILABLE]'
if ($IncludeWrappedRing) {
    $wrapRead = New-Guard @(
        "($ring&7)==0", "($ring&0xffff000000000000)==0xffff000000000000",
        ('$vvalid(' + $ring + '+0xfc00,0x400) != 0'), ('$vvalid(' + $ring + ',0x400) != 0')
    ) ".echo [ELISH-P2J-PREEMPT-RING-WRAP-BEGIN]; dd $ring+0xfc00 L100; dd $ring L100; .echo [ELISH-P2J-PREEMPT-RING-WRAP-END]" '.echo [ELISH-P2J-PREEMPT-RING-UNAVAILABLE]'
    $ringRead = New-Guard @("$wptr>=0x100") $ringRead $wrapRead
    $output = $output.Replace('.kd', '-wrap.kd')
}
if ($HoldForSave) {
    $output = $output.Replace('.kd', '-hold.kd')
}

$observe = New-Guard @(
    '@x0==@x20', '(@x20&0xffff000000000000)==0xffff000000000000', '$vvalid(@x20,0x12e0) != 0',
    "dwo($device+0x78)==0xdeadbeef", "(dwo($device+0x7c)&1)!=0",
    ('$vvalid(' + $progress + ',0x10) != 0'), ('$vvalid(' + $fences + ',0x58) != 0'),
    "dwo($progress)==0x4000", "$wptr<0x4000", "dwo($progress+0xc)-dwo($fences+8)==2"
) ('.echo [ELISH-P2J-PREEMPT-RAM-BEGIN]; .time; r x20; r x1; ' +
    "dq $device+0x1080 L1; dd $progress L4; dd $fences L3; dd $fences+0x28 L1; dd $fences+0x54 L1; " +
    $progressRead + '.echo [ELISH-P2J-PREEMPT-RAM-END]; ' + $ringRead + $qdiRead + '; r @$t18=@$t18+1')

$resume = '.if ((@$t18>=3) | (@$t19>=0x18)) { bc18; .echo [ELISH-P2J-PREEMPT-RETIRED] }; g'
if ($HoldForSave) {
    $resume = '.if (@$t17==1) { bc18; .echo [ELISH-P2J-SAVE-BIND-HOLD] } .else { ' + $resume + ' }'
}
$body = 'r @$t19=@$t19+1; ' + $observe + '; ' + $resume
$command = New-Guard @(
    ('$vvalid(' + $Module + '+0x1cd30,8) != 0'),
    "dwo($Module+0x1cd30)==0xaa0003f4", "dwo($Module+0x1cd34)==0xf9400e88"
) ($scratchInit + 'r @$t18=0; r @$t19=0; bp18 ' + $Module + '+0x1cd34 "' + $body +
    '"; bl18; .echo [ELISH-P2J-PREEMPT-ARMED]') '.echo [ELISH-P2J-PREEMPT-ARM-UNAVAILABLE]'

if ($command.Length -gt 3750 -or $command -match '[\r\n]') { throw "KD command envelope exceeded ($($command.Length))" }
[IO.File]::WriteAllText((Join-Path $PSScriptRoot $output), $command + [Environment]::NewLine, [Text.Encoding]::ASCII)
"PREEMPT_OBSERVER_GENERATED COMMAND_CHARS=$($command.Length)"
