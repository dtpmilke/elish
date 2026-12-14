$lsPath = "C:\Users\user\AppData\Local\Microsoft\Edge\User Data\Local State"
$content = Get-Content $lsPath -Raw
$json = $content | ConvertFrom-Json

Write-Output "=== Matching keys in Local State ==="
$json.PSObject.Properties | Where-Object { $_.Name -match 'gpu|crash|browser' } | ForEach-Object {
    Write-Output "Key: $($_.Name)"
    $_.Value | ConvertTo-Json -Depth 5 | Out-String | Write-Output
}
