$ErrorActionPreference = 'Continue'
$ev = Get-WinEvent -FilterHashtable @{LogName='System'; ProviderName='Microsoft-Windows-Kernel-Processor-Power'; StartTime=(Get-Date).AddMinutes(-40)} -ErrorAction SilentlyContinue | Sort-Object TimeCreated
foreach ($id in 54,55) { $e = $ev | Where-Object { $_.Id -eq $id } | Select-Object -First 1; if ($e) { "===== ID $id $($e.TimeCreated.ToString('T')) ====="; $e.Message } }
'--- distinct ids: ' + (($ev | Group-Object Id | ForEach-Object { '{0}x{1}' -f $_.Count,$_.Name }) -join ' ')
