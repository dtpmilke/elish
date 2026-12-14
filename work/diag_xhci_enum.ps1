Write-Host "=== 1. USBXHCI / USBHUB3 / Kernel-PnP events (last 5m) ==="
Get-WinEvent -FilterHashtable @{LogName='System'; StartTime=(Get-Date).AddMinutes(-5)} -MaxEvents 40 -EA SilentlyContinue |
    Where-Object { $_.ProviderName -match 'USB|URS|PnP|XHCI' } |
    Select-Object -First 15 |
    ForEach-Object { Write-Host "$($_.TimeCreated) [$($_.ProviderName) #$($_.Id)] $($_.Message.Substring(0,[Math]::Min(250,$_.Message.Length)))" }

Write-Host "=== 2. Check USBXHCI Device Resources (IRQ/Mem) ==="
Get-CimInstance Win32_AllocatedResource -EA SilentlyContinue | Where-Object { $_.Dependent -match 'QCOM0597' } | Select-Object Antecedent -First 10

Write-Host "=== 3. Check USBHUB3 & USBXHCI Problem / Status ==="
Get-PnpDevice -PresentOnly | Where-Object { $_.InstanceId -like 'USB\*' -or $_.InstanceId -like 'URS\*' } | Format-Table Status, Problem, FriendlyName, InstanceId -AutoSize
