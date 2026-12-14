# check_gpu_freq.ps1
$p = 'HKLM:\SOFTWARE\QCOM\Drivers\DxKMD\GRAPHICS\GRAPHICS_FREQ_CONTROL'
if (Test-Path $p) {
    Get-ItemProperty $p | Format-List | Out-String | Write-Host
} else {
    Write-Host "$p does not exist!"
}

# Check all keys under DxKMD
Get-ChildItem -Path 'HKLM:\SOFTWARE\QCOM\Drivers\DxKMD' -Recurse | ForEach-Object {
    $sub = $_.PSPath
    Write-Host "--- $sub ---"
    Get-ItemProperty $sub | Format-List | Out-String | Write-Host
}
