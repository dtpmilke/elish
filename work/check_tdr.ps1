# check_tdr.ps1
$events = Get-WinEvent -FilterHashtable @{LogName='System'} -MaxEvents 300 -ErrorAction SilentlyContinue | Where-Object {
    $_.Id -eq 4101 -or $_.ProviderName -match 'Display|Dxgkrnl|qcdx' -or $_.LevelDisplayName -match 'Ошиб|Критич|Error|Critical'
} | Select-Object TimeCreated, Id, ProviderName, LevelDisplayName, Message

$events | Format-Table -AutoSize TimeCreated, Id, ProviderName, LevelDisplayName | Out-String | Write-Host

if ($events) {
    $events | Select-Object -First 5 | Format-List TimeCreated, Id, ProviderName, Message | Out-String | Write-Host
}
