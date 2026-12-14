[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string]$KdFile,
    [Parameter(Mandatory=$true)][int]$Line,
    [string]$KdDir = 'C:\kd',
    [ValidateRange(1,3600)][int]$TimeoutSeconds = 45
)
# Send one physical line of a kd script file to the live debugger.
# Used instead of "$<file" because the ACK suffix that kd-send appends is
# swallowed by "$<" (it treats everything to end-of-line as a filename).
. (Join-Path 'C:\elish-pc\tools\kd' 'kd-send-core.ps1')
$lines = Get-Content -LiteralPath $KdFile
if ($Line -lt 1 -or $Line -gt $lines.Count) {
    [Console]::Error.WriteLine("line $Line out of range (file has $($lines.Count) lines)")
    exit 1
}
$cmd = $lines[$Line - 1]
Write-Output ("sending {0} chars from {1}:{2}" -f $cmd.Length, (Split-Path $KdFile -Leaf), $Line)
$result = Invoke-KdSend -KdDir $KdDir -Command $cmd -TimeoutSeconds $TimeoutSeconds
$result | ConvertTo-Json -Depth 8
if ($result.State -eq 'acknowledged') { exit 0 }
exit 2
