$ErrorActionPreference='Stop'
if ($env:COMPUTERNAME -ne 'REDACTED') { throw 'Unexpected host' }
$t=[DateTimeOffset]::Parse('2026-11-25T20:38:28.2512368+04:00')
$filter=@{LogName='Application'; StartTime=$t.AddSeconds(-2).LocalDateTime; EndTime=$t.AddSeconds(20).LocalDateTime; Id=1000,1001,1002}
try { $records=@(Get-WinEvent -FilterHashtable $filter -MaxEvents 25 -ErrorAction Stop) }
catch {
    if ($_.FullyQualifiedErrorId -notlike 'NoMatchingEventsFound,*') { throw }
    $records=@()
}
$records | ForEach-Object {
    $v=@($_.Properties | ForEach-Object Value)
    $images=@($v | Where-Object { $_ -is [string] -and $_ -match '^[-0-9a-zA-Z_.]+\.(exe|dll)$' } | Select-Object -First 5)
    [pscustomobject]@{ Time=$_.TimeCreated.ToString('o'); Id=$_.Id; Provider=$_.ProviderName; Images=$images -join ','
        PidMatch=[bool]($v -match '^(12116|0x0*2f54)$') }
} | Format-Table -AutoSize
"APPLICATION_CANDIDATES=$($records.Count)"
