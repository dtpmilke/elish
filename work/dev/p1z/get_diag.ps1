$ErrorActionPreference = 'Continue'
Write-Output "=== DETAILED DIAGNOSTICS ==="

$devId = "ACPI\VEN_QCOM&DEV_253A&SUBSYS_MTP08250&REV_0D1E\0"
$props = Get-PnpDeviceProperty -InstanceId $devId -ErrorAction SilentlyContinue
foreach ($p in $props) {
    if ($p.KeyName -match 'Problem|Status|Driver') {
        Write-Output "$($p.KeyName) = $($p.Data)"
    }
}

Write-Output "=== RECENT SYSTEM EVENTS ==="
$evs = Get-WinEvent -FilterHashtable @{LogName='System'} -MaxEvents 50 -ErrorAction SilentlyContinue
foreach ($e in $evs) {
    if ($e.ProviderName -match 'QCDX|Dxg|Display|BugCheck|Kernel|Service Control Manager' -or $e.LevelDisplayName -match 'Error|Warning') {
        Write-Output "[$($e.TimeCreated.ToString('HH:mm:ss'))] $($e.ProviderName) [Level=$($e.LevelDisplayName), Id=$($e.Id)]: $($e.Message.Trim())"
    }
}

Write-Output "=== DXGKRNL EVENTS ==="
$dxg = Get-WinEvent -ProviderName "Microsoft-Windows-DxgKrnl" -MaxEvents 20 -ErrorAction SilentlyContinue
if ($dxg) {
    foreach ($d in $dxg) {
        Write-Output "[$($d.TimeCreated.ToString('HH:mm:ss'))] Id=$($d.Id): $($d.Message.Trim())"
    }
} else {
    Write-Output "No DxgKrnl events found."
}
Write-Output "=== END DIAGNOSTICS ==="
