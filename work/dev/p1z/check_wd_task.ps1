$t = Get-ScheduledTask -TaskName 'elish-gpu-wd'
Write-Output "TaskName: $($t.TaskName)"
Write-Output "State: $($t.State)"
Write-Output "Triggers: $($t.Triggers | ConvertTo-Json -Compress)"
Write-Output "Actions: $($t.Actions | ConvertTo-Json -Compress)"
Write-Output "Principal: $($t.Principal | ConvertTo-Json -Compress)"
