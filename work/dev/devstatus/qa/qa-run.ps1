# QA orchestrator: runs every check as a child Windows PowerShell 5.1 process,
# aggregates findings, writes qa/out/qa-results.json + qa/out/summary.txt.
param(
    [string]$TargetDir = (Split-Path -Parent $PSScriptRoot),
    [string]$OutDir = (Join-Path (Split-Path -Parent $PSScriptRoot) 'qa\out')
)
. (Join-Path $PSScriptRoot 'lib\common.ps1')

Ensure-Dir $OutDir
$logsDir = Join-Path $OutDir 'logs'
Ensure-Dir $logsDir
$scriptPath = Join-Path $TargetDir 'devstatus.ps1'
$startedAt = (Get-Date).ToString('o')
$shaBefore = ''
if (Test-Path -LiteralPath $scriptPath) { $shaBefore = (Get-FileHash -LiteralPath $scriptPath -Algorithm SHA256).Hash }

$checks = @(
    @{ Name = 'SOURCE-SYNTAX-ENCODING'; Script = 'Check-Source.ps1' },
    @{ Name = 'STATIC-SAFETY'; Script = 'Check-Static.ps1' },
    @{ Name = 'LIVE-RUN'; Script = 'Check-Run.ps1' },
    @{ Name = 'SAFETY-NO-SIDE-EFFECTS'; Script = 'Check-Safety.ps1' },
    @{ Name = 'UNIT-TESTS'; Script = 'Check-Unit.ps1' },
    @{ Name = 'SAMPLE-AND-STRESS'; Script = 'Check-Sample-Stress.ps1' }
)

$results = New-Object System.Collections.ArrayList
$allFindings = New-Object System.Collections.ArrayList
Write-Host ('QA run against ' + $scriptPath)
Write-Host ('devstatus.ps1 sha256=' + $shaBefore)

foreach ($c in $checks) {
    $checkScript = Join-Path $PSScriptRoot $c.Script
    $logPath = Join-Path $logsDir ($c.Name + '.log')
    $errPath = Join-Path $logsDir ($c.Name + '.err.log')
    Write-Host ''
    Write-Host ('===== ' + $c.Name + ' =====')
    $run = Invoke-CapturedProcess -FilePath (Get-PowerShellExe) `
        -ArgumentList @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', $checkScript, '-TargetDir', $TargetDir, '-OutDir', $OutDir) `
        -WorkingDirectory $PSScriptRoot -TimeoutMs 600000 -StdOutPath $logPath -StdErrPath $errPath
    Write-Host $run.StdOutText
    if ($run.StdErrText.Trim().Length -gt 0) { Write-Host ('STDERR: ' + $run.StdErrText.Trim()) }
    $resultFile = switch ($c.Name) {
        'SOURCE-SYNTAX-ENCODING' { 'check-source.json' }
        'STATIC-SAFETY' { 'check-static.json' }
        'LIVE-RUN' { 'check-run.json' }
        'SAFETY-NO-SIDE-EFFECTS' { 'check-safety.json' }
        'UNIT-TESTS' { 'check-unit.json' }
        'SAMPLE-AND-STRESS' { 'check-sample-stress.json' }
    }
    $result = Read-JsonFile -Path (Join-Path $OutDir $resultFile)
    $entry = [ordered]@{
        check     = $c.Name
        script    = $c.Script
        exitCode  = $run.ExitCode
        wallMs    = $run.DurationMs
        passed    = if ($null -ne $result) { [bool]$result.Passed } else { $false }
        findings  = @()
        resultFile = $resultFile
    }
    if ($null -ne $result) {
        $entry.findings = @($result.Findings)
        foreach ($f in @($result.Findings)) { [void]$allFindings.Add(($c.Name + ' | ' + $f)) }
    } else {
        [void]$allFindings.Add(($c.Name + ' | F?: result JSON missing - check crashed or timed out; see log'))
        $entry.findings = @('result JSON missing - check crashed or timed out; see log')
    }
    if ($null -ne $result -and -not $result.Passed -and $entry.exitCode -eq 0) { $entry.exitCode = 'inconsistent' }
    [void]$results.Add([pscustomobject]$entry)
}

$shaAfter = ''
if (Test-Path -LiteralPath $scriptPath) { $shaAfter = (Get-FileHash -LiteralPath $scriptPath -Algorithm SHA256).Hash }
$finishedAt = (Get-Date).ToString('o')
$overallPass = ($allFindings.Count -eq 0)
$aggregate = [ordered]@{
    tool          = 'devstatus-qa'
    version       = 1
    startedAt     = $startedAt
    finishedAt    = $finishedAt
    hostPSVersion = $PSVersionTable.PSVersion.ToString()
    targetDir     = $TargetDir
    devstatusSha256 = $shaBefore
    devstatusSha256After = $shaAfter
    devstatusBytes = if (Test-Path -LiteralPath $scriptPath) { (Get-Item -LiteralPath $scriptPath).Length } else { 0 }
    overallPass   = $overallPass
    findingCount  = $allFindings.Count
    findings      = @($allFindings)
    checks        = @($results)
}
if ($shaBefore -ne $shaAfter) {
    $aggregate.overallPass = $false
    $aggregate.findings = @($aggregate.findings) + @('devstatus.ps1 changed during QA run - results invalid, rerun')
    $aggregate.findingCount = $aggregate.findings.Count
}
Write-JsonFile -Path (Join-Path $OutDir 'qa-results.json') -Object $aggregate

$summary = New-Object System.Text.StringBuilder
[void]$summary.AppendLine('devstatus QA summary')
[void]$summary.AppendLine('====================')
[void]$summary.AppendLine(('started:  ' + $startedAt))
[void]$summary.AppendLine(('finished: ' + $finishedAt))
[void]$summary.AppendLine(('sha256:   ' + $shaBefore))
[void]$summary.AppendLine(('bytes:    ' + $aggregate.devstatusBytes))
[void]$summary.AppendLine('')
foreach ($e in $results) {
    $verdict = 'FAIL'
    if ($e.passed) { $verdict = 'PASS' }
    [void]$summary.AppendLine(('[{0}] {1} exit={2} wallMs={3} findings={4}' -f $verdict, $e.check, $e.exitCode, $e.wallMs, @($e.findings).Count))
}
[void]$summary.AppendLine('')
if ($overallPass) { [void]$summary.AppendLine('OVERALL: PASS - 0 findings') } else { [void]$summary.AppendLine('OVERALL: FAIL - ' + $allFindings.Count + ' finding(s)') }
foreach ($f in $allFindings) { [void]$summary.AppendLine('  ' + $f) }
Write-Utf8NoBom -Path (Join-Path $OutDir 'summary.txt') -Text $summary.ToString()
Write-Host ''
Write-Host $summary.ToString()

if ($overallPass) { exit 0 } else { exit 1 }
