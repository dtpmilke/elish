$reg = Get-ItemProperty -Path "HKLM:\SYSTEM\CurrentControlSet\Services\qcdx"
Write-Host "ImagePath in Services\qcdx: $($reg.ImagePath)"

$files = Get-ChildItem "C:\Windows\System32\DriverStore\FileRepository\qcdx8250.inf_arm64_*"
foreach ($f in $files) {
    $sysPath = Join-Path $f.FullName "qcdxkm8250.sys"
    if (Test-Path $sysPath) {
        $h = Get-FileHash -Algorithm SHA1 $sysPath
        Write-Host "FileRepository: $($f.Name) -> $($h.Hash)"
    }
}
