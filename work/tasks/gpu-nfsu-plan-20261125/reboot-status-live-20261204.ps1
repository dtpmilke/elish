$ErrorActionPreference='Stop'
if ($env:COMPUTERNAME -ne 'REDACTED') { throw 'Unexpected host' }
$os=Get-CimInstance Win32_OperatingSystem
"NOW=$([DateTimeOffset]::Now.ToString('o')) LAST_BOOT=$($os.LastBootUpTime.ToString('o'))"
$since=[DateTimeOffset]::Parse('2026-12-04T18:55:40+04:00').LocalDateTime
$ids=12,13,41,1074,1001,4101,6005,6006,6008
Get-WinEvent -FilterHashtable @{LogName='System';StartTime=$since;Id=$ids} -MaxEvents 36 -ErrorAction SilentlyContinue | ForEach-Object {
    $payload = if ($_.Id -in 41,1074,1001,4101,6008) { ($_.Properties.Value | Select-Object -First 9) -join ' | ' } else { '' }
    [pscustomobject]@{At=$_.TimeCreated.ToString('o');Record=$_.RecordId;Id=$_.Id;Provider=$_.ProviderName;Payload=$payload} | ConvertTo-Json -Compress
}
Get-PnpDevice -Class Display -PresentOnly | Select-Object FriendlyName,Status,Problem | ConvertTo-Json -Compress
Get-CimInstance Win32_SystemDriver -Filter "Name='QCDX'" | Select-Object Name,State,Started | ConvertTo-Json -Compress
Get-Process -Name dwm,explorer,notepad,SystemSettings,Speed,ChatGPT -ErrorAction SilentlyContinue | Group-Object Name,SessionId | Select-Object Count,Name | ConvertTo-Json -Compress
