param([ValidatePattern('^qcdxkm8250(?:_p2j)?$')][string]$Module = 'qcdxkm8250', [switch]$IncludeRingTail)
$ErrorActionPreference = 'Stop'

function New-Guard([string[]]$Checks, [string]$Success, [string]$Failure) {
    $result = $Success
    for ($i = $Checks.Count - 1; $i -ge 0; $i--) {
        $result = '.if (' + $Checks[$i] + ') { ' + $result + ' }'
        if ($Failure) { $result += ' .else { ' + $Failure + ' }' }
    }
    return $result
}

$C = 'poi(@sp+0xf0)'
$A = "poi($C+0x60)"
$H = "poi($A+0x638)"
$P = "poi($H+0x12c8)"
$F = "poi($H+0x298)"
$data = ".echo [ELISH-P2J-FENCE-BEGIN]; ? $A; ? $H; dd $P L4; dd $F L3; .echo [ELISH-P2J-FENCE-END]"
if ($IncludeRingTail) {
    $R = "poi($H+0x12d8)"
    $tail = "$R+(dwo(@sp+0x80)-0x60)*4"
    $ring = New-Guard @(
        "poi($H+0x12d0)==poi(@sp+0x78)", "dwo($P)==0x4000", 'dwo(@sp+0x88)==0x4000',
        "dwo($P+8)==dwo(@sp+0x80)", 'dwo(@sp+0x80)>=0x60', 'dwo(@sp+0x80)<0x4000',
        "($R&0xffff000000000000)==0xffff000000000000", "($R&3)==0",
        ('$vvalid(' + $tail + ',0x180) != 0')
    ) (".echo [ELISH-P2J-RING-BEGIN]; dd $tail L60; .echo [ELISH-P2J-RING-END]") ''
    $data += '; ' + $ring
}
$sameH = New-Guard @(
    '@fp==@sp+0xf0', '$vvalid(@sp+0xf0,0x10) != 0', "poi(@sp+0xf8)==$Module+0x185f0",
    '$vvalid(@x25,0x28) != 0', "poi(@x25)==$Module+0x14c270",
    ('$vvalid(' + $C + ',0x78) != 0'),
    "poi($C+8)==$Module+0x1580c", "dwo($C+0x70)==0",
    ('$vvalid(' + $A + '+0x638,0x98) != 0'), "poi($A+0x6c8)==$Module+0x18330",
    ('$vvalid(' + $H + ',0x13c0) != 0'), "dwo($H+0x78)==0xdeadbeef",
    "(dwo($H+0x7c)&1)!=0", "poi($H+0x13b8)==@x25", "poi($H+0x10)==poi(@x25+0x20)",
    ('$vvalid(' + $P + ',0x10) != 0'), ('$vvalid(' + $F + ',0x0c) != 0')
) $data '.echo [ELISH-P2J-FENCE-UNAVAILABLE]'

$body = New-Guard @(
    "@pc==$Module+0x190a4", "dwo($Module+0x190a0)==0xd63f0260", '$vvalid(@sp+0x78,0x38) != 0'
) ('.echo [ELISH-P2J-CP-BEGIN]; dq @sp+0x78 L7; .time; r; .echo [ELISH-P2J-CP-END]; ' + $sameH) '.echo [ELISH-P2J-CP-UNAVAILABLE]'

$command = New-Guard @(
    ('$vvalid(' + $Module + '+0x190a0,8) != 0'), "dwo($Module+0x190a0)==0xd63f0260",
    "dwo($Module+0x190a4)==0x52800037", "poi($Module+0x14c288)==$Module+0x1fc60"
) ('bp16 /1 ' + $Module + '+0x190a4 "' + $body + '; g"; bl16; .echo [ELISH-P2J-CP-ARMED]') '.echo [ELISH-P2J-CP-ARM-UNAVAILABLE]'

if ($command.Length -gt 3750 -or $command -match '[\r\n]') { throw "KD command envelope exceeded ($($command.Length))" }
[IO.File]::WriteAllText((Join-Path $PSScriptRoot 'observe-cp.kd'), $command + [Environment]::NewLine, [Text.Encoding]::ASCII)
[IO.File]::WriteAllText((Join-Path $PSScriptRoot 'observe-cp-now.kd'), $body + [Environment]::NewLine, [Text.Encoding]::ASCII)
"CP_OBSERVER_GENERATED COMMAND_CHARS=$($command.Length)"

$resetBody = New-Guard @('$vvalid(@x1,8) != 0', 'dwo(@x1)==0', 'dwo(@x1+4)==0') `
    '.echo [ELISH-P2J-RESET-BEGIN]; .time; r x0; dd @x1 L2; .echo [ELISH-P2J-RESET-END]' '.echo [ELISH-P2J-RESET-OTHER-NODE]'
$reset = New-Guard @(
    ('$vvalid(' + $Module + '+0x299fd0,4) != 0'), "dwo($Module+0x299fd0)==0xa9bc53f3"
) ('bp17 /1 ' + $Module + '+0x299fd0 "' + $resetBody + '; g"; bl17; .echo [ELISH-P2J-RESET-ARMED]') '.echo [ELISH-P2J-RESET-ARM-UNAVAILABLE]'
[IO.File]::WriteAllText((Join-Path $PSScriptRoot 'observe-reset.kd'), $reset + [Environment]::NewLine, [Text.Encoding]::ASCII)
