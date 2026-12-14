$lines = Get-Content "C:\elish\edge.log"
$lines | Select-Object -Last 35 | Out-String | Write-Output
