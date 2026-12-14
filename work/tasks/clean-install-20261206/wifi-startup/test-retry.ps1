$ErrorActionPreference = 'Stop'
$scratch = Join-Path $PSScriptRoot 'offline-check'
New-Item -ItemType Directory -Path $scratch -Force | Out-Null
$rootBefore = $env:SystemRoot
$testId = 'PCI\VEN_17CB&DEV_1101&SUBSYS_010817CB&REV_01\test'
$testState = @{ Ready=$false; Disabled=$false; Mode=0x20; FailStart=$false; Steps=(New-Object 'System.Collections.Generic.List[string]') }

function Get-PnpDevice {
    param([switch]$PresentOnly,[string]$InstanceId,$ErrorAction)
    if ($InstanceId -notlike 'PCI\VEN_17CB&DEV_1101*') { throw 'Unexpected PnP query' }
    if ($testState.Ready) { [pscustomobject]@{InstanceId=$testId;Status='OK';Problem='CM_PROB_NONE'} }
    else { [pscustomobject]@{InstanceId=$testId;Status='Error';Problem='CM_PROB_FAILED_START'} }
}
function Get-NetAdapter {
    param([switch]$Physical,$ErrorAction)
    if ($testState.Ready) { [pscustomobject]@{InterfaceDescription='Qualcomm QCA639x';Status='Disconnected'} }
}
function Get-ItemProperty {
    param([string]$LiteralPath,[string]$Name)
    if ($Name -ne 'Mode' -or $LiteralPath -notlike '*\elishpcie') { throw 'Unexpected property query' }
    @{Mode=$testState.Mode}
}
function Set-ItemProperty {
    param([string]$LiteralPath,[string]$Name,[int]$Value,[string]$Type)
    if ($Name -ne 'Mode' -or $LiteralPath -notlike '*\elishpcie') { throw 'Unexpected property write' }
    $testState.Mode = $Value
    $testState.Steps.Add("mode=$Value")
}
function Disable-PnpDevice {
    param([string]$InstanceId,[switch]$Confirm)
    if ($InstanceId -ne $testId) { throw 'Wrong disable target' }
    $testState.Disabled=$true
    $testState.Steps.Add('disable')
}
function Enable-PnpDevice {
    param([string]$InstanceId,[switch]$Confirm)
    if ($InstanceId -ne $testId -or $testState.Mode -ne 0x20) { throw 'Mode not restored before enable' }
    $testState.Steps.Add('enable')
    $testState.Disabled=$false
    $testState.Ready=$true
}
function sc.exe([string]$Action,[string]$Name) {
    if ($Name -ne 'elishpcie' -or -not $testState.Disabled -or $testState.Mode -ne 0x1000) { throw 'Wrong hardware sequence' }
    $testState.Steps.Add($Action)
    $global:LASTEXITCODE = if ($testState.FailStart -and $Action -eq 'start') { 5 } else { 0 }
}
function Start-Sleep([int]$Seconds) {}

try {
    $env:SystemRoot=$scratch
    & (Join-Path $PSScriptRoot 'retry.ps1')
    if ($LASTEXITCODE -ne 0 -or ($testState.Steps -join ',') -ne 'disable,mode=4096,start,stop,mode=32,enable') {
        throw 'Power-cycle order or login-independent execution failed'
    }
    $testState.Steps.Clear()
    & (Join-Path $PSScriptRoot 'retry.ps1')
    if ($LASTEXITCODE -ne 0 -or $testState.Steps.Count -ne 0) { throw 'A healthy adapter must not be reset' }
    $testState.Ready=$false
    $testState.FailStart=$true
    & (Join-Path $PSScriptRoot 'retry.ps1')
    if ($LASTEXITCODE -eq 0 -or $testState.Disabled -or $testState.Mode -ne 0x20 -or
        ($testState.Steps -join ',') -ne 'disable,mode=4096,start,stop,mode=32,enable') {
        throw 'A helper failure must restore the mode and re-enable the adapter'
    }
    'WIFI_RETRY_MOCK_PASS'
} finally { $env:SystemRoot=$rootBefore }
