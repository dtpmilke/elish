# kd-break.ps1 v3: ask the wrapper for a break-in and wait for its confirmed result.
# Exit: 0 ok/already_break, 4 wrapper dead, 11 pending, 20 nak_break_failed, 21 no target, 22 kd dead, 23 timeout.
# ASCII-only file.
[CmdletBinding(PositionalBinding = $false)]
param([string]$KdDir = '', [int]$TimeoutSeconds = 90)
. (Join-Path $PSScriptRoot 'kdv3-lib.ps1')
$r = Invoke-KdBreakRequest -KdDir $KdDir -TimeoutSeconds $TimeoutSeconds
ConvertTo-Json -InputObject $r -Depth 5
exit ([int]$r.ExitCode)
