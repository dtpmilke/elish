$ErrorActionPreference = 'Stop'
$log = Join-Path $env:SystemRoot 'elish-wifi-startup.log'
$prefix = 'PCI\VEN_17CB&DEV_1101&SUBSYS_010817CB&REV_01\*'
$service = 'HKLM:\SYSTEM\CurrentControlSet\Services\elishpcie'

function Write-Status([string]$Message) {
    Add-Content -LiteralPath $log -Value ('{0:o} {1}' -f (Get-Date),$Message) -Encoding UTF8
}

function Get-Adapter {
    $nodes = @(Get-PnpDevice -PresentOnly -InstanceId $prefix -ErrorAction SilentlyContinue)
    if ($nodes.Count -gt 1) { throw 'More than one matching QCA6390 adapter' }
    if ($nodes.Count -eq 1) { $nodes[0] }
}

function Test-NetworkInterface {
    param([string]$InstanceId)
    $node = Get-PnpDevice -PresentOnly -InstanceId $InstanceId -ErrorAction SilentlyContinue
    if (-not $node -or $node.Status -ne 'OK' -or $node.Problem -ne 'CM_PROB_NONE') { return $false }
    return [bool](Get-NetAdapter -Physical -ErrorAction SilentlyContinue |
        Where-Object { $_.InterfaceDescription -like 'Qualcomm QCA639x*' -and $_.Status -ne 'Not Present' })
}

try {
    Write-Status 'START'
    $deadline = (Get-Date).AddSeconds(100)
    do {
        $adapter = Get-Adapter
        if ($adapter -and (Test-NetworkInterface $adapter.InstanceId)) {
            Write-Status 'WIFI_READY_NO_RESET'
            exit 0
        }
        if ($adapter -and $adapter.Problem -eq 'CM_PROB_FAILED_START') { break }
        if ($adapter -and $adapter.Problem -eq 'CM_PROB_DISABLED') {
            Write-Status 'USER_DISABLED'
            exit 0
        }
        Start-Sleep -Seconds 3
    } while ((Get-Date) -lt $deadline)
    if (-not $adapter) { throw 'QCA6390 was not enumerated on PCIe' }
    if ($adapter.Problem -ne 'CM_PROB_FAILED_START') { throw "Adapter state does not justify reset: $($adapter.Problem)" }

    $id = $adapter.InstanceId
    $defaultMode = (Get-ItemProperty -LiteralPath $service -Name Mode).Mode
    if ($defaultMode -ne 0x20) { throw 'Unexpected PCIe helper mode' }
    for ($try=1; $try -le 5; $try++) {
        Write-Status "RESET_ATTEMPT=$try"
        $disabled = $false
        try {
            Disable-PnpDevice -InstanceId $id -Confirm:$false
            $disabled = $true
            Start-Sleep -Seconds 2
            Set-ItemProperty -LiteralPath $service -Name Mode -Value 0x1000 -Type DWord
            $started = & sc.exe start elishpcie
            $startResult = $LASTEXITCODE
            Write-Status "PCIE_START_RESULT=$startResult"
            if ($startResult -ne 0) { throw "PCIe helper failed to start: $($started -join ' ')" }
            Start-Sleep -Seconds 3
        } finally {
            try {
                & sc.exe stop elishpcie | Out-Null
                Set-ItemProperty -LiteralPath $service -Name Mode -Value $defaultMode -Type DWord
            } finally {
                if ($disabled) { Enable-PnpDevice -InstanceId $id -Confirm:$false }
            }
        }
        $deadline = (Get-Date).AddSeconds(45)
        do {
            if (Test-NetworkInterface $id) {
                Write-Status "WIFI_READY_AFTER_RESET=$try"
                exit 0
            }
            $node=Get-PnpDevice -PresentOnly -InstanceId $id -ErrorAction SilentlyContinue
            if ($node -and $node.Problem -eq 'CM_PROB_FAILED_START') { break }
            Start-Sleep -Seconds 3
        } while ((Get-Date) -lt $deadline)
        if (-not $node -or $node.Problem -ne 'CM_PROB_FAILED_START') {
            throw 'QCA6390 did not return to the expected Code 10 state'
        }
    }
    throw 'QCA6390 failed all bounded retries'
} catch {
    Write-Status "FAIL $($_.Exception.Message)"
    exit 1
}
