$ErrorActionPreference='Stop'
if ($env:COMPUTERNAME -ne 'REDACTED') { throw 'Unexpected host' }

"LOCAL_AT=$([DateTimeOffset]::Now.ToString('o'))"
$os=Get-CimInstance Win32_OperatingSystem
"LAST_BOOT=$($os.LastBootUpTime.ToString('o'))"
$filter = "*[System[((Provider[@Name='Microsoft-Windows-Kernel-General'] and (EventID=1 or EventID=12 or EventID=13)) or (Provider[@Name='Microsoft-Windows-Kernel-Power'] and (EventID=41 or EventID=42 or EventID=107 or EventID=109)) or EventID=1074 or EventID=1001 or EventID=4101 or EventID=6005 or EventID=6006 or EventID=6008)]]"
$rows = @(Get-WinEvent -LogName System -FilterXPath $filter -MaxEvents 24)
foreach ($row in $rows) {
    $payload = if ($row.Id -in 1,41,1074,1001,4101,6008) { ($row.Properties.Value | Select-Object -First 10) -join ' | ' } else { '' }
    [pscustomobject]@{At=$row.TimeCreated.ToString('o');Record=$row.RecordId;Id=$row.Id;Provider=$row.ProviderName;Payload=$payload} | ConvertTo-Json -Compress
}
Get-PnpDevice -Class Display -PresentOnly | Select-Object FriendlyName,Status,Problem | ConvertTo-Json -Compress
Get-CimInstance Win32_SystemDriver -Filter "Name='QCDX'" | Select-Object Name,State,Started | ConvertTo-Json -Compress
Get-Process -Name dwm,explorer,Speed,ChatGPT -ErrorAction SilentlyContinue | Group-Object Name,SessionId | Select-Object Count,Name | ConvertTo-Json -Compress
'BLACK_SCREEN_SYSTEM_READ_OK'
