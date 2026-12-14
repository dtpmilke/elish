# Run dxdiag to XML
if (-not (Test-Path "C:\elish\dxdiag.xml") -or ((Get-Item "C:\elish\dxdiag.xml").LastWriteTime -lt (Get-Date).AddMinutes(-10))) {
    Write-Output "Running dxdiag /x C:\elish\dxdiag.xml..."
    Start-Process -FilePath "dxdiag.exe" -ArgumentList "/x C:\elish\dxdiag.xml" -Wait
    Start-Sleep -Seconds 2
}

if (Test-Path "C:\elish\dxdiag.xml") {
    [xml]$dx = Get-Content "C:\elish\dxdiag.xml"
    $disp = $dx.DxDiag.DisplayDevices.DisplayDevice
    Write-Output "=== DXDIAG Display Device ==="
    $disp | ForEach-Object {
        [ordered]@{
            CardName = $_.CardName
            Manufacturer = $_.Manufacturer
            ChipType = $_.ChipType
            DACType = $_.DACType
            DisplayMemory = $_.DisplayMemory
            DedicatedMemory = $_.DedicatedMemory
            SharedMemory = $_.SharedMemory
            DriverVersion = $_.DriverVersion
            DriverModel = $_.DriverModel
            D3D11Status = $_.D3D11Status
            D3D12Status = $_.D3D12Status
            FeatureLevels = $_.FeatureLevels
            DriverNodeStrongName = $_.DriverNodeStrongName
        }
    } | Format-List | Out-String | Write-Output

    Write-Output "=== DXVA2 Modes in DXDIAG ==="
    $dx.DxDiag.DisplayDevices.DisplayDevice.DXVA2Modes | Out-String | Write-Output
} else {
    Write-Output "dxdiag.xml not found"
}
