$id = 'ACPI\VEN_QCOM&DEV_253A&SUBSYS_MTP08250&REV_011E\0'
$drvPath = 'C:\Windows\System32\DriverStore\FileRepository\qcdx8250.inf_arm64_a5505ccbf9897acf\qcdxkm8250.sys'

$res = @{}
$res['before_status'] = (Get-PnpDevice -InstanceId $id).Status

Write-Host "Disabling GPU device..."
Disable-PnpDevice -InstanceId $id -Confirm:$false -ErrorAction Continue
Start-Sleep -Seconds 3

$res['disabled_status'] = (Get-PnpDevice -InstanceId $id).Status

# Test if file can be opened for writing now
try {
    $fs = [System.IO.File]::Open($drvPath, [System.IO.FileMode]::Open, [System.IO.FileAccess]::ReadWrite, [System.IO.FileShare]::None)
    $res['can_write_while_disabled'] = $true
    $fs.Close()
} catch {
    $res['can_write_while_disabled'] = $_.Exception.Message
}

Write-Host "Re-enabling GPU device..."
Enable-PnpDevice -InstanceId $id -Confirm:$false -ErrorAction Continue
Start-Sleep -Seconds 6

$res['after_status'] = (Get-PnpDevice -InstanceId $id).Status
$res | ConvertTo-Json | Set-Content 'C:\elish\unlock_result.json'
