$ErrorActionPreference = 'Continue'
Write-Output "=== TABLET STATUS ==="
$svc = Get-ItemProperty -Path "HKLM:\SYSTEM\CurrentControlSet\Services\QCDX" -ErrorAction SilentlyContinue
if ($svc) {
    Write-Output "QCDX Service Start = $($svc.Start)"
} else {
    Write-Output "QCDX Service not found in registry"
}

$dstSys = "C:\Windows\System32\DriverStore\FileRepository\qcdx8250.inf_arm64_a5505ccbf9897acf\qcdxkm8250.sys"
if (Test-Path $dstSys) {
    $h = (Get-FileHash -Algorithm SHA1 $dstSys).Hash
    Write-Output "DriverStore qcdxkm8250.sys SHA1 = $h"
    $sig = Get-AuthenticodeSignature $dstSys
    Write-Output "DriverStore signature status = $($sig.Status)"
} else {
    Write-Output "DriverStore qcdxkm8250.sys NOT FOUND!"
}

$dxkmd = Get-ItemProperty -Path "HKLM:\SOFTWARE\QCOM\Drivers\DxKMD" -ErrorAction SilentlyContinue
if ($dxkmd) {
    Write-Output "DxKMD DDRHighestBankBit = $($dxkmd.DDRHighestBankBit)"
    Write-Output "DxKMD UBWCEnable = $($dxkmd.UBWCEnable)"
    Write-Output "DxKMD GmemSize = $($dxkmd.GmemSize)"
} else {
    Write-Output "DxKMD registry key not found (defaults used by driver)"
}

$gpu = Get-PnpDevice -Class Display -ErrorAction SilentlyContinue
if ($gpu) {
    foreach ($d in $gpu) {
        Write-Output "Display Device: $($d.FriendlyName) [$($d.InstanceId)] Status=$($d.Status) Problem=$($d.Problem)"
    }
}
Write-Output "=== END STATUS ==="
