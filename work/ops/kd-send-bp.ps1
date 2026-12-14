[CmdletBinding()]
param(
    [string]$KdFile = 'C:\kd\a2-gmu.kd',
    [int]$Line = 3,
    [string]$Base = 'fffff80127a00000',
    [string]$Rva = '1d194',
    [int]$TimeoutSeconds = 45
)
# Re-target the breakpoint line from "<module>+<rva>" to an absolute address.
# Needed because "bu module+offset" fails with "unqualified symbol" when the
# module is not in the loaded-module list yet (kdbg treats it as a symbol).
. (Join-Path 'C:\elish-pc\tools\kd' 'kd-send-core.ps1')
$lines = Get-Content -LiteralPath $KdFile
$cmd = $lines[$Line - 1]
if ($cmd -notmatch '^bu\s+\S+') { [Console]::Error.WriteLine('line does not start with bu: ' + $cmd.Substring(0, 60)); exit 1 }
$addr = [UInt64]::Parse($Base, 'HexNumber') + [UInt64]::Parse($Rva, 'HexNumber')
$abs = '0x{0:x16}' -f $addr
$new = $cmd -replace '^bu\s+\S+', ('bp ' + $abs)
Write-Output ("bp at {0} (base {1} + 0x{2})" -f $abs, $Base, $Rva)
$result = Invoke-KdSend -KdDir 'C:\kd' -Command $new -TimeoutSeconds $TimeoutSeconds
$result | ConvertTo-Json -Depth 8
if ($result.State -eq 'acknowledged') { exit 0 }
exit 2
