[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][ValidateSet('HFI', 'SMMU')][string]$Event,
    [Parameter(Mandatory = $true)][ValidatePattern('^[a-zA-Z0-9][a-zA-Z0-9-]{0,47}$')][string]$Tag,
    [string]$KdDir = 'C:\kd',
    [switch]$ValidateOnly
)
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot '../../../tools/kd-v3/kdv3-lib.ps1')
$pc = if ($Event -eq 'HFI') { '0x10920' } else { '0x3bac' }
$template = if ($Event -eq 'HFI') { 'fwt2-hfi-capture.kdc' } else { 'fwt2-smmu-capture.kdc' }
$action = Get-Content -LiteralPath (Join-Path $PSScriptRoot $template) |
    Where-Object { $_.Trim() -and -not $_.StartsWith('#') } |
    ForEach-Object { $_.Replace('C:/kd/log/fwt2-', ('{0}/log/{1}-' -f $KdDir.Replace('\', '/'), $Tag)) }
$guard = if ($Event -eq 'HFI') { @('@pc == qcdxkm8250+0x10920','@w0 == 0x497','@lr == qcdxkm8250+0x2bec5c','@x21 != 0','@x19 != 0','@$t18 == @x21','@$t17 == @x19') } else { @('@pc == qcdxkm8250+0x3bac') }
$command = ($action -join '; ') + '; .echo [FWT3-CAPTURE-END]'
foreach ($condition in @($guard)[($guard.Count-1)..0]) { $command = '.if ('+$condition+') { '+$command+' } .else { .echo [FWT3-WRONG-PC] }' }
$checked = Test-KdCommandLine -Line $command -AllowDanger
if (-not $checked.Ok) { throw ($checked.Errors -join ', ') }
if ($ValidateOnly) { "VALIDATED $Event $($command.Length) characters"; exit 0 }

$state = Get-KdStatus $KdDir
if (-not $state.Alive -or $state.EffectiveState -ne 'break') { throw 'Need confirmed KD stop' }
if (Test-Path -LiteralPath (Join-Path $KdDir 'blocked-request.json')) { throw 'Prior KD request is unresolved' }
$log = Join-Path $KdDir 'log'
if (Get-ChildItem -LiteralPath $log -Filter "$Tag-*.bin") { throw 'Capture tag already used' }
$result = Invoke-KdSend -KdDir $KdDir -Command $command -AllowDanger -TimeoutSeconds 25 -LockWaitSeconds 3
$result | ConvertTo-Json -Depth 8
if ($result.ExitCode -ne 0 -or $result.BootId -ne $state.BootId -or
    $result.Output -notmatch '(?m)^\s*(?:(?:\d+:\s*)?kd>\s*)*\[FWT3-CAPTURE-END\]\s*$') {
    throw 'Capture failed or stop changed. Inspect before continuing.'
}
$expected = if ($Event -eq 'HFI') {
    @{ 'hfi-q118'=0x90; 'hfi-q120obj'=0x100; 'hfi-qdata'=0x3000; 'gmu-log'=0x4000;
       'ring-hfi-l0'=0x2800; 'ring-hfi-l1'=0x780; 'H'=0x1c00 }
} else { @{ 'ring-flt-l0'=0x2800; 'ring-flt-l1'=0x780; 'ring-flt-l2'=0x280 } }
foreach ($part in $expected.Keys) {
    $file = Get-Item -LiteralPath (Join-Path $log "$Tag-$part.bin")
    if ($file.Length -ne $expected[$part]) { throw "Incomplete capture: $($file.Name)" }
}
"CAPTURE_OK Boot=$($state.BootId) Event=$Event Tag=$Tag; coordinator can clear the corresponding breakpoint and resume"
