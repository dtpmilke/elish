$ErrorActionPreference = 'Continue'
$dst = "C:\Windows\System32\drivers\QcXhciFilter8250.sys"
Copy-Item "C:\elish\QcXhciFilter8250.sys" $dst -Force

$sig = Get-AuthenticodeSignature $dst
Write-Host "Signature on tablet: Status=$($sig.Status) Subject=$($sig.SignerCertificate.Subject)"
if ($sig.Status -ne 'Valid') {
    Write-Host "ABORT: signature not Valid!"
    exit 1
}

# Register service QcXhciFilter (exact params from QcXhciFilter8250.inf)
$svcKey = "HKLM:\SYSTEM\CurrentControlSet\Services\QcXhciFilter"
New-Item -Path $svcKey -Force | Out-Null
New-Item -Path "$svcKey\Parameters" -Force | Out-Null
Set-ItemProperty -Path $svcKey -Name "Type" -Value 1 -Type DWord
Set-ItemProperty -Path $svcKey -Name "Start" -Value 3 -Type DWord
Set-ItemProperty -Path $svcKey -Name "ErrorControl" -Value 1 -Type DWord
Set-ItemProperty -Path $svcKey -Name "ImagePath" -Value "\SystemRoot\System32\drivers\QcXhciFilter8250.sys" -Type ExpandString
Set-ItemProperty -Path $svcKey -Name "DisplayName" -Value "Qualcomm(R) USB3(TM) eXtensible Host Controller Filter" -Type String
Set-ItemProperty -Path "$svcKey\Parameters" -Name "BootFlags" -Value 4 -Type DWord
Set-ItemProperty -Path "$svcKey\Parameters" -Name "VerboseOn" -Value 1 -Type DWord

# Attach LowerFilters to URS\VEN_QCOM&DEV_0597&SUBSYS_MTP08250&HOST\3&4281cf3&0&0
$hostKey = "HKLM:\SYSTEM\CurrentControlSet\Enum\URS\VEN_QCOM&DEV_0597&SUBSYS_MTP08250&HOST\3&4281cf3&0&0"
Set-ItemProperty -Path $hostKey -Name "LowerFilters" -Value @("QcXhciFilter") -Type MultiString
Write-Host "Attached LowerFilters=QcXhciFilter to URS0 HOST"

# Restart HOST device so QcXhciFilter loads under USBXHCI
Write-Host "Restarting URS\VEN_QCOM&DEV_0597&SUBSYS_MTP08250&HOST\3&4281cf3&0&0..."
& pnputil /restart-device "URS\VEN_QCOM&DEV_0597&SUBSYS_MTP08250&HOST\3&4281cf3&0&0" 2>&1 | ForEach-Object { Write-Host $_ }
Write-Host "PNPUTIL EXIT: $LASTEXITCODE"
Start-Sleep -Seconds 4

Write-Host "=== QcXhciFilter service & USB devices ==="
Get-Service QcXhciFilter, USBXHCI | Format-Table Name, Status, StartType -AutoSize
Get-PnpDevice -PresentOnly | Where-Object {
    $_.InstanceId -like 'USB\*' -or $_.InstanceId -like 'URS\*' -or $_.Class -eq 'Mouse'
} | Format-Table Status, Problem, Service, FriendlyName, InstanceId -AutoSize
