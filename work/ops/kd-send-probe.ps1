[CmdletBinding()]
param(
    [string]$KdFile = 'C:\kd\b1-probe.kd',
    [Parameter(Mandatory = $true)][string]$Base,
    [int]$TimeoutSeconds = 30
)
# Send every line of a .kd template to kd, substituting {BASE} with the runtime
# module base (e.g. fffff80127a00000). Waits for ACK on each line.
. (Join-Path 'C:\elish-pc\tools\kd' 'kd-send-core.ps1')
$lines = Get-Content -LiteralPath $KdFile | Where-Object { $_.Trim() -ne '' }
$i = 0
foreach ($line in $lines) {
    $i++
    $cmd = $line.Replace('{BASE}', '0x' + $Base)
    $first = $cmd.Substring(0, [Math]::Min(70, $cmd.Length))
    Write-Output ("[{0}/{1}] {2}" -f $i, $lines.Count, $first)
    $result = Invoke-KdSend -KdDir 'C:\kd' -Command $cmd -TimeoutSeconds $TimeoutSeconds
    Write-Output ("    state={0}" -f $result.State)
    if ($result.State -ne 'acknowledged') {
        Write-Output ($result | ConvertTo-Json -Depth 6)
        exit 2
    }
}
Write-Output 'ALL-SENT'
exit 0
