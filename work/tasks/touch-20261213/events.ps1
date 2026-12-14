$ErrorActionPreference='Stop'
$events=Get-WinEvent -Path "$PSScriptRoot/20261213-130441/System.evtx"
$boot=$events|Where-Object {$_.ProviderName -eq 'Microsoft-Windows-Kernel-General' -and $_.Id -eq 12}|Select-Object -First 1
if(!$boot){throw 'boot missing'}
$current=$events|Where-Object RecordId -ge $boot.RecordId
"BootRecord=$($boot.RecordId) Boot=$($boot.TimeCreated.ToString('o')) Last=$($current[0].TimeCreated.ToString('o'))"
$current|Where-Object {$_.ProviderName -match 'Kernel-General' -and $_.Id -in 1,22,24}|Select-Object -First 8 |ForEach-Object {"$($_.RecordId) $($_.TimeCreated.ToString('o')) "+(($_.Properties|Select-Object -First 4 -ExpandProperty Value) -join ',')}
$current|Where-Object {$_.ProviderName -match 'Kernel-Power' -and $_.Id -in 42,107,506,507}|Group-Object Id|Select-Object Name,Count
$current|Where-Object {$_.Level -in 1,2,3}|Group-Object ProviderName,Id|Sort-Object Count -Descending|Select-Object -First 12 Name,Count|Format-Table
$matchesNvt=@($current|Where-Object {$_.ToXml() -match 'NVTBB|NT36523|Novatek'})
"Novatek events: $($matchesNvt.Count)"
$matchesNvt|Select-Object -First 8 RecordId,TimeCreated,ProviderName,Id
$current|Where-Object {$_.ProviderName -eq 'Microsoft-Windows-Kernel-Power' -and $_.Id -in 506,507}|Select-Object RecordId,TimeCreated,Id|Format-Table
$current|Where-Object {$_.ProviderName -eq 'Microsoft-Windows-Kernel-PnP' -and $_.Id -eq 219}|ForEach-Object { "$($_.RecordId) $($_.TimeCreated) " + (($_.Properties|Select-Object -First 4 -ExpandProperty Value) -join ',') }
