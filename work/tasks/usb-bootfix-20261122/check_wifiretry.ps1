Get-Content C:\Windows\elish-wifi.log -Tail 6
'---ssh'
Get-Content C:\Windows\elish-ssh.log -Tail 2
'---task'
$i = Get-ScheduledTaskInfo -TaskPath '\elish\' -TaskName WiFiRetry
"LastRunTime=$($i.LastRunTime) LastTaskResult=$($i.LastTaskResult)"
'---qca6390'
$d = Get-PnpDevice -InstanceId 'PCI\VEN_17CB&DEV_1101*' | Select-Object -First 1
"$($d.Status) $($d.Problem)"
'---sshd'
(Get-Service sshd).Status
(Get-FileHash -Algorithm SHA1 C:\ProgramData\ssh\sshd_config).Hash
Select-String -Path C:\ProgramData\ssh\sshd_config -Pattern 'ListenAddress' | ForEach-Object { $_.Line }
