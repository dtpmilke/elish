param([switch]$Manual)
if (-not $Manual) { exit 0 }
$ErrorActionPreference = 'SilentlyContinue'
$prmKey = "HKLM:\SYSTEM\CurrentControlSet\Enum\ACPI\QCOM0597\0\Device Parameters"
Set-ItemProperty -Path $prmKey -Name RoleSwitchMode -Value 1 -Type DWord
& pnputil /restart-device "ACPI\QCOM0597\0" | Out-Null
Set-ItemProperty -Path $prmKey -Name RoleSwitchMode -Value 3 -Type DWord
Start-Sleep -Seconds 2
sc.exe create elishotg type= kernel start= demand binPath= C:\Windows\System32\drivers\elishotg.sys | Out-Null
sc.exe start elishotg | Out-Null
Start-Sleep -Milliseconds 500
sc.exe stop elishotg | Out-Null
Start-Sleep -Milliseconds 500
$hub = Get-PnpDevice -PresentOnly | Where-Object { $_.InstanceId -like 'USB\ROOT_HUB30\*' } | Select-Object -First 1
if ($hub) {
    & pnputil /restart-device $hub.InstanceId | Out-Null
}
