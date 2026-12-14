# check_display_adapters.ps1
Get-PnpDevice -Class Display | ForEach-Object {
    [PSCustomObject]@{
        FriendlyName = $_.FriendlyName
        InstanceId = $_.InstanceId
        Status = $_.Status
        Problem = $_.Problem
    }
} | Format-Table -AutoSize | Out-String | Write-Host
