[xml]$t = schtasks /query /tn elish-gpu-wd /xml
Write-Output '=== Triggers ==='
$t.Task.Triggers.OuterXml
Write-Output '=== Principal ==='
$t.Task.Principal.UserId + ' / ' + $t.Task.Principal.LogonType
Write-Output '=== Settings ==='
$t.Task.Settings.OuterXml
