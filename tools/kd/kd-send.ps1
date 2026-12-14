[CmdletBinding(DefaultParameterSetName='Command')]
param(
    [Parameter(Mandatory=$true, ParameterSetName='Command')][string]$Command,
    [Parameter(Mandatory=$true, ParameterSetName='Continue')][switch]$Continue,
    [Parameter(ParameterSetName='Command')][switch]$AllowContinue,
    [string]$KdDir = 'C:\kd',
    [ValidateRange(1,3600)][int]$TimeoutSeconds = 30
)

. (Join-Path $PSScriptRoot 'kd-send-core.ps1')
try {
    if ($PSCmdlet.ParameterSetName -eq 'Continue') {
        $result = Invoke-KdSend -KdDir $KdDir -Command 'g' -AllowContinue -TimeoutSeconds $TimeoutSeconds
    } else {
        $result = Invoke-KdSend -KdDir $KdDir -Command $Command -AllowContinue:$AllowContinue -TimeoutSeconds $TimeoutSeconds
    }
    $result | ConvertTo-Json -Depth 8
    if ($result.State -eq 'acknowledged') { exit 0 }
    if ($result.State -eq 'dispatched_not_completed') { exit 3 }
    exit 2
} catch {
    [Console]::Error.WriteLine($_.Exception.Message)
    exit 1
}
