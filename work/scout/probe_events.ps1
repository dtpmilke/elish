$ErrorActionPreference = 'Continue'
$since = (Get-Date).AddHours(-3)
$ev = Get-WinEvent -FilterHashtable @{ LogName = 'System'; StartTime = $since } -ErrorAction SilentlyContinue
Write-Output ("== system events since {0} (total {1})" -f $since.ToString('yyyy-MM-dd HH:mm'), $ev.Count)

$ev | Where-Object {
    $_.ProviderName -match 'qcdx|Adreno|Display|Kernel-Power|WHEA|BugCheck|amdkmd|BasicDisplay' -or
    $_.Message -match 'qcdx|Adreno|QCOM253A|GPU'
} | Sort-Object TimeCreated | ForEach-Object {
    $m = ($_.Message -replace '\s+', ' ')
    if ($m.Length -gt 220) { $m = $m.Substring(0, 220) + '...' }
    "{0:HH:mm:ss}  id={1,-5} {2,-9} {3,-22} {4}" -f $_.TimeCreated, $_.Id, $_.LevelDisplayName, $_.ProviderName, $m
}

Write-Output "== previous shutdown / bugcheck"
$ev | Where-Object { $_.Id -in 41, 1001, 6008, 4101, 14, 13 } | Sort-Object TimeCreated | ForEach-Object {
    $m = ($_.Message -replace '\s+', ' ')
    if ($m.Length -gt 300) { $m = $m.Substring(0, 300) + '...' }
    "{0:MM-dd HH:mm:ss}  id={1,-5} {2,-22} {3}" -f $_.TimeCreated, $_.Id, $_.ProviderName, $m
}
Write-Output "EVENTS-DONE"
