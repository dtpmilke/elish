$ErrorActionPreference = 'Continue'
$hostBase = "HKLM:\SYSTEM\CurrentControlSet\Enum\URS\VEN_QCOM&DEV_0597&SUBSYS_MTP08250&HOST\3&4281cf3&0&0\Device Parameters"
$dmaKey = "$hostBase\DMA Management"
$msiKey = "$hostBase\Interrupt Management\MessageSignaledInterruptProperties"

Write-Host "=== 1. Disable DMA Remapping & MSI on USBXHCI (use direct phys DMA & GIC SPI) ==="
Set-ItemProperty -Path $dmaKey -Name "RemappingSupported" -Value 0 -Type DWord -EA SilentlyContinue
Set-ItemProperty -Path $dmaKey -Name "RemappingFlags"     -Value 0 -Type DWord -EA SilentlyContinue
Set-ItemProperty -Path $msiKey -Name "MSISupported"       -Value 0 -Type DWord -EA SilentlyContinue

Write-Host "=== 2. Restart URS0 HOST controller ==="
& pnputil /restart-device "URS\VEN_QCOM&DEV_0597&SUBSYS_MTP08250&HOST\3&4281cf3&0&0" 2>&1 | ForEach-Object { Write-Host $_ }
Start-Sleep -Seconds 3

Write-Host "=== 3. Clear VBUS override via one-shot elishotg ==="
Remove-Item C:\Windows\elishotg.log -EA SilentlyContinue
sc.exe start elishotg 2>&1 | Out-Null
Start-Sleep -Seconds 1
sc.exe stop elishotg 2>&1 | Out-Null
if (Test-Path C:\Windows\elishotg.log) { Get-Content C:\Windows\elishotg.log }

Start-Sleep -Seconds 3
Write-Host "=== 4. Check USB Root Hub Ports & Connected Devices ==="
powershell -NoProfile -ExecutionPolicy Bypass -File C:\elish\probe_usbhub.ps1 2>&1
Get-PnpDevice -PresentOnly | Where-Object {
    $_.InstanceId -like 'USB\*' -or $_.Class -eq 'Mouse' -or ($_.Class -eq 'HIDClass' -and $_.InstanceId -like 'HID\VID_*')
} | Format-Table Status, Problem, Service, FriendlyName, InstanceId -AutoSize
