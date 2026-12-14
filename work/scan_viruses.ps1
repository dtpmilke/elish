Write-Host "=== Windows Defender Status ==="
$status = Get-MpComputerStatus
[PSCustomObject]@{
    AntivirusEnabled = $status.AntivirusEnabled
    RealTimeProtection = $status.RealTimeProtectionEnabled
    SignatureVersion = $status.AntivirusSignatureVersion
    LastUpdated = $status.AntivirusSignatureLastUpdated
} | Format-List

Write-Host "=== Active Threat Detections ==="
$threats = Get-MpThreatDetection
if ($threats) {
    $threats | Select-Object ThreatID, InitialDetectionTime, Resources
} else {
    Write-Host "No threats detected by Windows Defender."
}

Write-Host "=== Threat History ==="
$history = Get-MpThreat
if ($history) {
    $history | Select-Object ThreatName, SeverityID, IsActive
} else {
    Write-Host "Threat history is clean."
}

Write-Host "=== Scanning C:\Games\GTAVC with Windows Defender ==="
Start-MpScan -ScanType CustomScan -ScanPath "C:\Games\GTAVC"
Write-Host "Scan completed."

Write-Host "=== SHA256 Hashes of Executables in C:\Games\GTAVC ==="
Get-ChildItem -Path "C:\Games\GTAVC" -Recurse -Filter "*.exe" | ForEach-Object {
    [PSCustomObject]@{
        Name = $_.Name
        SHA256 = (Get-FileHash $_.FullName -Algorithm SHA256).Hash
    }
} | Format-Table -AutoSize
