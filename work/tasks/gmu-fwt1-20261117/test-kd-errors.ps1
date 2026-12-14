# Offline regression tests for the active v3 diagnostic classifier. No KD/session access.
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot '../../../tools/kd-v3/kdv3-lib.ps1')
$cases = @(
    @{ Name='memory'; Text="Memory access error at ') == poi(@`$t18+0x1a48))'"; Hard=1; Soft=0 },
    @{ Name='incomplete-file'; Text='Unable to read memory at ffffe680`1b023818, file is incomplete'; Hard=1; Soft=0 },
    @{ Name='incomplete-file-echo'; Text='0: kd> .echo Unable to read memory at x, file is incomplete'; Hard=0; Soft=0 },
    @{ Name='incomplete-file-wrapper'; Text='>>> .echo Unable to read memory at x, file is incomplete'; Hard=0; Soft=0 },
    @{ Name='bad-register-at'; Text="Bad register error at '@`$t20 '"; Hard=1; Soft=0 },
    @{ Name='prompt-register'; Text="0: kd> Bad register error at '@`$t20 '"; Hard=1; Soft=0 },
    @{ Name='caret-register'; Text="1: kd>                 ^ Bad register error in 'r `$t21'"; Hard=1; Soft=0 },
    @{ Name='plain-syntax'; Text='Syntax error'; Hard=1; Soft=0 },
    @{ Name='resolve'; Text='Could not resolve symbol'; Hard=1; Soft=0 },
    @{ Name='legacy-soft'; Text=' ^ Arithmetic error in expression'; Hard=0; Soft=1 },
    @{ Name='wrapper-echo'; Text='>>> .echo Memory access error at x'; Hard=0; Soft=0 },
    @{ Name='prompt-echo'; Text='0: kd> .echo Memory access error at x'; Hard=0; Soft=0 },
    @{ Name='echo-caret'; Text='0: kd> .echo ^ Bad register error in command'; Hard=0; Soft=0 },
    @{ Name='printf'; Text='kd> .printf "Syntax error"'; Hard=0; Soft=0 },
    @{ Name='breakpoint-command'; Text='0: kd> bu qcdx+0x1 ".echo Memory access error"'; Hard=0; Soft=0 },
    @{ Name='normal'; Text='0: kd> x0=0000000000000000'; Hard=0; Soft=0 }
)
foreach ($case in $cases) {
    $result = Get-KdCmdErrors $case.Text
    if (@($result.Hard).Count -ne $case.Hard -or @($result.Soft).Count -ne $case.Soft) {
        throw ('FAIL {0}: hard={1} soft={2}' -f $case.Name,@($result.Hard).Count,@($result.Soft).Count)
    }
}
$marker = '__KD_ACK_regression_END__'
if (Test-KdAckInText "0: kd> .echo $marker" $marker) { throw 'Input echo was accepted as ACK' }
if (Test-KdAckInText ">>> .echo $marker" $marker) { throw 'Wrapper echo was accepted as ACK' }
if (-not (Test-KdAckInText "0: kd> $marker" $marker)) { throw 'Actual ACK was not accepted' }
$transcript = "0: kd> .echo capture`r`nMemory access error at 0000000000000000`r`n$marker`r`n"
if (-not (Test-KdAckInText $transcript $marker) -or @( (Get-KdCmdErrors $transcript).Hard ).Count -ne 1) { throw 'ACK must not hide a command error' }
Write-Output ('PASS: {0} diagnostic cases, 3 ACK cases, 1 failed-command-with-ACK case' -f $cases.Count)
