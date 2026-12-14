$ErrorActionPreference = 'Stop'
$since = (Get-Date).AddHours(-2)
$boot = @(Get-WinEvent -FilterHashtable @{LogName='System'; ProviderName='Microsoft-Windows-Kernel-General'; Id=12; StartTime=$since} -ErrorAction SilentlyContinue)
$desktop = @(Get-WinEvent -FilterHashtable @{LogName='System'; ProviderName='Microsoft-Windows-Winlogon'; Id=7001; StartTime=$since} -ErrorAction SilentlyContinue)
$rows = @()
foreach ($item in @($boot) + @($desktop)) {
    $rows += [ordered]@{utc=$item.TimeCreated.ToUniversalTime().ToString('o'); id=$item.Id; record=$item.RecordId; provider=$item.ProviderName; log='System'}
}
$user = [Environment]::UserName
$security = @(Get-WinEvent -FilterHashtable @{LogName='Security'; Id=4624; StartTime=$since} -ErrorAction SilentlyContinue)
foreach ($item in $security) {
    $fields = @{}
    foreach ($field in ([xml]$item.ToXml()).Event.EventData.Data) { $fields[$field.Name] = $field.InnerText }
    if ($fields.LogonType -in @('2','11') -and $fields.TargetUserName -eq $user) {
        $rows += [ordered]@{utc=$item.TimeCreated.ToUniversalTime().ToString('o'); id=4624; record=$item.RecordId; log='Security'; type=$fields.LogonType; user=$user}
    }
}
ConvertTo-Json -InputObject $rows -Depth 3
