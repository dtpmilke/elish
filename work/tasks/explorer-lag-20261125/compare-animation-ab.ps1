param([string]$Directory = $PSScriptRoot, [switch]$Driven)
$ErrorActionPreference = 'Stop'
$variant = if ($Driven) { '-driven' } else { '' }
$log = Get-Content -LiteralPath (Join-Path $Directory "animation-ab$variant-run.log")
$marks = @{}
foreach ($line in $log) {
    if ($line -match '^(\S+) (BASELINE|ANIMATION_OFF|RESTORED)=(True|False)\s*$') {
        $marks[$Matches[2]] = [pscustomobject]@{
            Time = [DateTimeOffset]::Parse($Matches[1])
            Value = $Matches[3] -eq 'True'
        }
    }
}
if ($marks.Count -ne 3 -or -not $marks.BASELINE.Value -or $marks.ANIMATION_OFF.Value -or -not $marks.RESTORED.Value) {
    'ANIMATION_AB_NOT_COMPARABLE'
    $log | Select-String -Pattern 'BASELINE|ANIMATION_OFF|RESTORED|SKIPPED|ERROR'
    return
}
$a0 = $marks.BASELINE.Time
$b0 = $marks.ANIMATION_OFF.Time
$b1 = $marks.RESTORED.Time
if ($a0 -ge $b0 -or $b0 -ge $b1) { throw 'Invalid phase timestamps' }
$bounds = @(
    @{ Name='baseline'; From=$a0; To=$b0 },
    @{ Name='animation-off'; From=$b0; To=$b1 }
)
$etl = (Resolve-Path (Join-Path $Directory "elish-explorer-animation-ab$variant-20261125.etl")).Path
$filter = "*[System[(Provider[@Name='Microsoft-Windows-Dwm-Core'] and EventID=16) or (Provider[@Name='Microsoft-Windows-Win32k'] and EventID=26) or (Provider[@Name='Microsoft-Windows-DxgKrnl'] and (EventID=540 or EventID=541))]]"
$events = @(Get-WinEvent -Path $etl -Oldest -FilterXPath $filter)
foreach ($phase in $bounds) {
    $subset = @($events | Where-Object { $t = [DateTimeOffset]$_.TimeCreated; $t -ge $phase.From -and $t -lt $phase.To })
    $focus = @($subset | Where-Object ProviderName -eq 'Microsoft-Windows-Win32k' | ForEach-Object {
        $v=@($_.Properties | ForEach-Object Value)
        [pscustomobject]@{ Time=$_.TimeCreated.ToString('o'); OldPid=$v[1]; NewPid=$v[2] }
    })
    $present = @($subset | Where-Object ProviderName -eq 'Microsoft-Windows-Dwm-Core')
    $gaps = @(for ($i=1; $i -lt $present.Count; $i++) {
        ($present[$i].TimeCreated-$present[$i-1].TimeCreated).TotalMilliseconds
    })
    $maxGap = $null
    if ($gaps.Count) { $maxGap = [Math]::Round(($gaps | Measure-Object -Maximum).Maximum,1) }
    [pscustomobject]@{
        Phase=$phase.Name
        From=$phase.From.ToString('o')
        To=$phase.To.ToString('o')
        FocusCount=$focus.Count
        FocusTransitions=$focus
        PresentStopCount=$present.Count
        MaxPresentGapMs=$maxGap
        TimeoutTimes=@($subset | Where-Object ProviderName -eq 'Microsoft-Windows-DxgKrnl' |
            ForEach-Object { [pscustomobject]@{ Time=$_.TimeCreated.ToString('o'); Id=$_.Id } })
    } | ConvertTo-Json -Depth 6 -Compress
}
