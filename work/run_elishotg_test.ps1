$ErrorActionPreference = 'Continue'
$prmKey = "HKLM:\SYSTEM\CurrentControlSet\Enum\ACPI\QCOM0597\0\Device Parameters"
Set-ItemProperty -Path $prmKey -Name RoleSwitchMode -Value 1 -Type DWord
& pnputil /restart-device "ACPI\QCOM0597\0" 2>&1 | Out-Null
Set-ItemProperty -Path $prmKey -Name RoleSwitchMode -Value 3 -Type DWord
Start-Sleep -Seconds 3

Write-Host "=== 1. Check xHCI & Root Hub ==="
Get-PnpDevice -PresentOnly | Where-Object { $_.InstanceId -like 'URS\*' -or $_.InstanceId -like 'USB\*' } | Format-Table Status, FriendlyName, InstanceId -AutoSize

Write-Host "=== 2. Run one-shot elishotg.sys (clear VBUS override & dump DWC3/xHCI/QSCRATCH) ==="
Remove-Item C:\Windows\elishotg.log -EA SilentlyContinue
sc.exe create elishotg type= kernel start= demand binPath= C:\Windows\System32\drivers\elishotg.sys 2>&1 | Out-Null
sc.exe start elishotg 2>&1 | ForEach-Object { Write-Host $_ }
Start-Sleep -Seconds 1
sc.exe stop elishotg 2>&1 | ForEach-Object { Write-Host $_ }

Write-Host "=== 3. elishotg.log ==="
if (Test-Path C:\Windows\elishotg.log) { Get-Content C:\Windows\elishotg.log } else { Write-Host "NO LOG!" }

Start-Sleep -Seconds 3
Write-Host "=== 4. USB / Mouse devices after elishotg ==="
Get-PnpDevice -PresentOnly | Where-Object {
    $_.InstanceId -like 'USB\*' -or $_.Class -eq 'Mouse'
} | Format-Table Status, Problem, FriendlyName, InstanceId -AutoSize
