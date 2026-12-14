$ErrorActionPreference = 'Continue'
$out = New-Object System.Collections.Generic.List[string]
$since = (Get-Date).AddHours(-3)
$ev = Get-WinEvent -FilterHashtable @{ LogName = 'System'; StartTime = $since } -ErrorAction SilentlyContinue
$out.Add(("== system events since {0} (total {1})" -f $since.ToString('yyyy-MM-dd HH:mm'), $ev.Count))

$out.Add("== level<=3 (error/critical) events")
foreach ($e in ($ev | Sort-Object TimeCreated)) {
    if ($e.Level -le 3) {
        $m = ($e.Message -replace '\s+', ' ')
        if ($m.Length -gt 240) { $m = $m.Substring(0, 240) + '...' }
        $out.Add(("{0:HH:mm:ss}  id={1,-5} {2,-9} {3,-26} {4}" -f $e.TimeCreated, $e.Id, $e.LevelDisplayName, $e.ProviderName, $m))
    }
}

$out.Add("== GPU-device related (any level)")
foreach ($e in ($ev | Where-Object { $_.ProviderName -match 'qcdx|Adreno|QCOM|Display' } | Sort-Object TimeCreated)) {
    $m = ($e.Message -replace '\s+', ' ')
    if ($m.Length -gt 240) { $m = $m.Substring(0, 240) + '...' }
    $out.Add(("{0:HH:mm:ss}  id={1,-5} {2,-9} {3,-26} {4}" -f $e.TimeCreated, $e.Id, $e.LevelDisplayName, $e.ProviderName, $m))
}

$out.Add("== boot / shutdown markers")
foreach ($e in ($ev | Where-Object { $_.Id -in 41, 1001, 6008, 6005, 6006, 12, 13 } | Sort-Object TimeCreated)) {
    $m = ($e.Message -replace '\s+', ' ')
    if ($m.Length -gt 300) { $m = $m.Substring(0, 300) + '...' }
    $out.Add(("{0:MM-dd HH:mm:ss}  id={1,-5} {2,-26} {3}" -f $e.TimeCreated, $e.Id, $e.ProviderName, $m))
}
$out.Add("EVENTS-DONE")
$out | Out-File -FilePath 'C:\elish\pkg\probe_events.txt' -Encoding UTF8
Write-Output ("wrote C:\elish\pkg\probe_events.txt lines=" + $out.Count)
