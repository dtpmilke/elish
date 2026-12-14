# QA check 6: sample output comparison + stress/repeat pass.
param(
    [string]$TargetDir = (Split-Path -Parent $PSScriptRoot),
    [string]$OutDir = (Join-Path (Split-Path -Parent $PSScriptRoot) 'qa\out')
)
. (Join-Path $PSScriptRoot 'lib\common.ps1')

$r = New-Result 'SAMPLE-AND-STRESS'
$scriptPath = Join-Path $TargetDir 'devstatus.ps1'
$samplePath = Join-Path $TargetDir 'SAMPLE-OUTPUT.txt'
$workDir = Join-Path $OutDir 'sample-stress'
Ensure-Dir $workDir

# ---------------- SAMPLE-OUTPUT.txt ----------------
Add-Evidence $r ('sample: ' + $samplePath)
if (-not (Test-Path -LiteralPath $samplePath)) {
    Add-Finding $r ('F' + ($r.Findings.Count + 2)) 'SAMPLE-OUTPUT.txt' 'file missing' 'Test-Path=False' 'save real ASCII run output'
} else {
    $sb = Get-FileBytes -Path $samplePath
    $stext = Get-BytesText -Bytes $sb
    $sNon = Find-FirstNonAscii -Bytes $sb -StartIndex 0
    Add-Evidence $r ('sample bytes=' + $sb.Length + ' nonAsciiOffset=' + $sNon)
    if ($sNon -ge 0) { Add-Finding $r ('F' + ($r.Findings.Count + 2)) 'SAMPLE-OUTPUT.txt' ('contains non-ASCII byte at offset ' + $sNon) ('byte=0x' + $sb[$sNon].ToString('X2') + ' line=' + (($stext -split "`n")[($stext.Substring(0, $sNon) -split "`n").Count - 1])) 'regenerate sample as pure ASCII' }
    $sLines = @($stext -split "`r?`n")
    $commentLines = @()
    for ($i = 0; $i -lt $sLines.Count; $i++) {
        if ($sLines[$i] -match '^\s*(#|;|REM\s|//)') { $commentLines += ('line ' + ($i + 1) + ': ' + $sLines[$i]) }
    }
    if ($commentLines.Count -gt 0) { Add-Finding $r ('F' + ($r.Findings.Count + 2)) 'SAMPLE-OUTPUT.txt' 'sample contains comment lines' ($commentLines -join '; ') 'sample must be raw run output only, no comments' }
    else { Add-Evidence $r 'sample: no comment lines' }

    $sFirst = Get-FirstLine -Text $stext
    $sJson = $null
    try { $sJson = $sFirst | ConvertFrom-Json } catch { Add-Finding $r ('F' + ($r.Findings.Count + 2)) 'SAMPLE-OUTPUT.txt:1' 'sample first line is not valid JSON' ($sFirst.Substring(0, [Math]::Min(200, $sFirst.Length))) 'sample must start with the raw JSON line' }

    $fresh = Invoke-DevStatus -ScriptPath $scriptPath -OutDir $workDir -Label 'sample-fresh'
    $fFirst = Get-FirstLine -Text $fresh.StdOutText
    $fJson = $null
    try { $fJson = $fFirst | ConvertFrom-Json } catch { Add-Finding $r ('F' + ($r.Findings.Count + 2)) 'live run' 'fresh run first line is not valid JSON' $fFirst 'fix JSON output' }
    if ($null -ne $sJson -and $null -ne $fJson) {
        $sKeys = @($sJson.PSObject.Properties.Name | Sort-Object)
        $fKeys = @($fJson.PSObject.Properties.Name | Sort-Object)
        if (($sKeys -join ',') -ne ($fKeys -join ',')) { Add-Finding $r ('F' + ($r.Findings.Count + 2)) 'SAMPLE-OUTPUT.txt' 'sample JSON keys differ from live run' ('sample=' + ($sKeys -join ',') + ' live=' + ($fKeys -join ',')) 'regenerate SAMPLE-OUTPUT.txt from a real run' }
        else { Add-Evidence $r ('sample/live top-level keys match: ' + ($sKeys -join ',')) }
        if ($sJson.state -ne $fJson.state) { Add-Finding $r ('F' + ($r.Findings.Count + 2)) 'SAMPLE-OUTPUT.txt' 'sample state differs from live run' ('sample=' + $sJson.state + ' live=' + $fJson.state) 'regenerate sample after final implementation' }
        else { Add-Evidence $r ('sample/live state match: ' + $sJson.state) }
        $sView = Get-TextJson (Get-ConsistencyView -Node $sJson)
        $fView = Get-TextJson (Get-ConsistencyView -Node $fJson)
        if ($sView -ne $fView) { Add-Finding $r ('F' + ($r.Findings.Count + 2)) 'SAMPLE-OUTPUT.txt' 'sample content differs from live run beyond time/age/ms fields' ('sample=' + $sView + ' live=' + $fView) 'regenerate SAMPLE-OUTPUT.txt from actual output' }
        else { Add-Evidence $r 'sample/live content consistent apart from time/age/ms fields' }
        $sSummary = @($stext -split "`r?`n" | Select-Object -Skip 1 | Where-Object { $_.Trim().Length -gt 0 })
        $fSummary = @($fresh.StdOutText -split "`r?`n" | Select-Object -Skip 1 | Where-Object { $_.Trim().Length -gt 0 })
        Add-Evidence $r ('sample summary lines=' + $sSummary.Count + ' live summary lines=' + $fSummary.Count)
        if ($sSummary.Count -ne $fSummary.Count) { Add-Evidence $r 'WARN: sample/live summary line count differs (tolerated, summarised below)' }
    }
}

# ---------------- STRESS: 5 consecutive runs ----------------
$stressDir = Join-Path $workDir 'stress'
Ensure-Dir $stressDir
$procBefore = Get-ProcessSnapshot
$state0 = $null
$sizes = @(); $walls = @(); $states = @()
for ($i = 1; $i -le 5; $i++) {
    $run = Invoke-DevStatus -ScriptPath $scriptPath -OutDir $stressDir -Label ('stress' + $i)
    $sizes += $run.StdOutBytes.Length
    $walls += $run.DurationMs
    if ($run.ExitCode -ne 0) { Add-Finding $r ('F' + ($r.Findings.Count + 2)) ('stress run ' + $i) ('non-zero exit code ' + $run.ExitCode) ('stderr=' + $run.StdErrText.Trim()) 'must exit 0 every time' }
    $first = Get-FirstLine -Text $run.StdOutText
    $json = $null
    try { $json = $first | ConvertFrom-Json } catch { Add-Finding $r ('F' + ($r.Findings.Count + 2)) ('stress run ' + $i) 'first line not JSON' $first 'stable JSON output' }
    if ($null -ne $json) {
        $states += $json.state
        if ($null -eq $state0) { $state0 = $json.state }
        elseif ($json.state -ne $state0) { Add-Finding $r ('F' + ($r.Findings.Count + 2)) ('stress run ' + $i) ('state changed between runs: ' + $state0 + ' -> ' + $json.state) ('states=' + ($states -join ',')) 'output must be stable under unchanged environment' }
    }
    $nonAscii = Find-FirstNonAscii -Bytes $run.StdOutBytes -StartIndex 0
    if ($nonAscii -ge 0) { Add-Finding $r ('F' + ($r.Findings.Count + 2)) ('stress run ' + $i) ('non-ASCII stdout at offset ' + $nonAscii) '' 'ASCII only' }
    if ($run.StdOutBytes.Length -ge 4096) { Add-Finding $r ('F' + ($r.Findings.Count + 2)) ('stress run ' + $i) ('stdout too large: ' + $run.StdOutBytes.Length + ' bytes (limit 4096)') ('bytes=' + $run.StdOutBytes.Length) 'keep output compact' }
    Start-Sleep -Milliseconds 500
    $procNow = Get-ProcessSnapshot
    $new = Compare-ProcessSnapshot -Before $procBefore -After $procNow
    foreach ($p in $new) {
        if ($p.Name -ieq 'adb') { continue }
        Add-Finding $r ('F' + ($r.Findings.Count + 2)) ('stress run ' + $i) ('leftover process after run: ' + $p.Name + ' pid=' + $p.Id) ('startUtc=' + $p.StartUtc) 'terminate own children before exit'
    }
    $procBefore = $procNow
}
Add-Evidence $r ('stress: 5 runs exit0=' + (($r.Findings | Where-Object { $_ -like '*stress run*exit*' }).Count -eq 0))
Add-Evidence $r ('stress wallMs=' + ($walls -join ',') + ' min=' + ($walls | Measure-Object -Minimum).Minimum + ' max=' + ($walls | Measure-Object -Maximum).Maximum)
Add-Evidence $r ('stress stdoutBytes=' + ($sizes -join ',') + ' (all < 4096)')
Add-Evidence $r ('stress states=' + ($states -join ','))
$r.Metrics['stressWallMs'] = @($walls)
$r.Metrics['stressSizes'] = @($sizes)

Format-Result $r | Out-Null
Write-JsonFile -Path (Join-Path $OutDir 'check-sample-stress.json') -Object $r
if (-not $r.Passed) { exit 1 } else { exit 0 }
