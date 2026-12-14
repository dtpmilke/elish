$cache = "C:\Users\user\AppData\Local\D3DSCache"
if (Test-Path $cache) {
    $files = Get-ChildItem $cache -Recurse -File
    $total = ($files | Measure-Object -Property Length -Sum).Sum
    Write-Host "Total D3DSCache files: $($files.Count), Total size: $([math]::Round($total / 1MB, 2)) MB"
    $files | Sort-Object LastWriteTime -Descending | Select-Object -First 10 | Format-Table Name, Length, LastWriteTime -AutoSize | Out-String | Write-Host
}
