$lines = Get-Content "C:\elish\edge.log"
$lines | Select-String -Pattern "exit|terminat|loss|lost|kill|gpu" | Select-Object -Last 25 | Out-String | Write-Output
