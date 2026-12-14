$ErrorActionPreference = 'Continue'
Get-ChildItem 'C:\elish\fo2*.log','C:\elish\pad.log','C:\elish\run_fo2_800p.ps1' -ErrorAction SilentlyContinue | ForEach-Object {
    Write-Output "=== $($_.Name) ==="
    Get-Content $_.FullName -TotalCount 40 | Out-String | Write-Output
}
Write-Output "=== Running interactive session check ==="
quser 2>&1 | Out-String | Write-Output
