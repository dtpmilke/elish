Write-Host "Running Repair-Volume -DriveLetter C -SpotFix..."
try {
    $res = Repair-Volume -DriveLetter C -SpotFix
    Write-Host "SpotFix result: $res"
} catch {
    Write-Host "SpotFix error: $_"
}
Write-Host "Checking fsutil dirty query C:..."
fsutil dirty query C:
