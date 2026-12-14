# runner_subpages.ps1
$taskScript = Get-Content 'C:\elish-pc\work\test_subpages.ps1' -Raw
$remoteTask = "C:\elish\task_subpages.ps1"
$remoteRes = "C:\elish\subpages_res.json"
Remove-Item $remoteRes -Force -ErrorAction SilentlyContinue

$ps = $taskScript + "`n`$results | ConvertTo-Json | Set-Content 'C:\elish\subpages_res.json'"
$ps | Set-Content -Encoding UTF8 'C:\elish-pc\work\task_subpages_wrapped.ps1'
