$bad = Get-PnpDevice | Where-Object { 
    $_.Status -ne 'OK' -and 
    $_.Problem -ne 'CM_PROB_NONE' -and 
    $_.Problem -ne 'CM_PROB_PHANTOM' -and
    $_.Problem -ne 'CM_PROB_NOT_CONFIGURED' -and
    $_.Problem -ne '28'
}
Write-Output "=== DEVICES WITH REAL ERRORS / DISABLED ==="
foreach ($b in $bad) {
    Write-Output "[$($b.Status)] $($b.FriendlyName) | $($b.InstanceId) | Problem: $($b.Problem)"
}
