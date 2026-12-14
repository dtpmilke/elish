# inspect_edge_crash_detail.ps1
Get-WinEvent -FilterHashtable @{LogName='Application'} -MaxEvents 50 -ErrorAction SilentlyContinue |
    Where-Object { $_.ProviderName -match 'Edge|Error' } |
    Select-Object -First 5 |
    Format-List TimeCreated, Id, ProviderName, Message | Out-String | Write-Host
