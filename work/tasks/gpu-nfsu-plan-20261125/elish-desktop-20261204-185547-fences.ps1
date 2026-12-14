$ErrorActionPreference='Stop'
$etl=(Resolve-Path (Join-Path $PSScriptRoot 'elish-REDACTED-185547.etl')).Path
$fences=@([uint64]4854,[uint64]4855,[uint64]4856)
$filter="*[System[Provider[@Name='Microsoft-Windows-DxgKrnl'] and (EventID=175 or EventID=176 or EventID=177 or EventID=178) and TimeCreated[@SystemTime>='2026-12-04T15:00:02.000Z' and @SystemTime<='2026-12-04T15:00:12.000Z']]]"
$queued=@{}
$matching=@{}
Get-WinEvent -Path $etl -Oldest -FilterXPath $filter | ForEach-Object {
    $v=@($_.Properties | ForEach-Object Value)
    if ($_.Id -eq 178 -and $v.Count -ge 10) {
        $key="{0}/{1}" -f $v[0],$v[2]
        $queued[$key]=[pscustomobject]@{At=$_.TimeCreated.ToString('o'); Pid=$_.ProcessId; Tid=$_.ThreadId; Present=$v[7]; Size=$v[3]}
    } elseif ($_.Id -eq 175 -and $v.Count -ge 7 -and [uint64]$v[3] -in $fences) {
        $key="{0}/{1}" -f $v[0],$v[4]
        $matching[[uint64]$v[3]]=[ordered]@{
            Fence=[uint64]$v[3]; Submit=$_.TimeCreated.ToString('o'); Sequence=$v[4]
            Context=[string]$v[0]; Queue=$queued[$key]; Complete=$null; Preempted=$null
        }
    } elseif ($_.Id -eq 177 -and $v.Count -ge 8 -and [uint64]$v[2] -in $fences) {
        $packet=$matching[[uint64]$v[2]]
        if ($packet -and $packet.Context -eq [string]$v[0] -and $packet.Sequence -eq $v[3]) {
            $packet.Notified=$_.TimeCreated.ToString('o')
            $packet.InterruptType=$v[4]
            $packet.FaultedVirtualAddress=$v[6]
            $packet.PageFaultFlags=$v[7]
        }
    } elseif ($_.Id -eq 176 -and $v.Count -ge 5 -and [uint64]$v[2] -in $fences) {
        $packet=$matching[[uint64]$v[2]]
        if ($packet -and $packet.Context -eq [string]$v[0] -and $packet.Sequence -eq $v[3]) {
            $packet.Complete=$_.TimeCreated.ToString('o')
            $packet.Preempted=$v[4]
        }
    }
}
foreach ($f in $fences) {
    if ($matching.ContainsKey($f)) { [pscustomobject]$matching[$f] | ConvertTo-Json -Depth 4 -Compress }
    else { [pscustomobject]@{Fence=$f; MissingSubmit=$true} | ConvertTo-Json -Compress }
}
