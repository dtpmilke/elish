[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$taskRoot = $PSScriptRoot
$workspace = (Resolve-Path (Join-Path $taskRoot '..\..\..')).Path
$manifest = Get-Content -LiteralPath (Join-Path $taskRoot 'ROOT-OPERATIONS-BOUNDARY.json') -Raw -Encoding UTF8 | ConvertFrom-Json
$failures = [System.Collections.Generic.List[string]]::new()
$allowedClassifications = @('device-operation','device-observation','device-orchestration','device-deployment','host-network-observation','local-tooling')
$requiredPolicyDocuments = @('docs/COMMANDS.md','docs/RUNBOOK.md','docs/TASK-WORKFLOW.md')
$expectedRootFiles = @(Get-ChildItem -LiteralPath $workspace -File | Where-Object { $_.Extension -in @('.ps1','.cmd','.bat','.py','.sh') } | ForEach-Object { [string]$_.Name } | Sort-Object)
$declaredFiles = @($manifest.files | ForEach-Object { [string]$_.path } | Sort-Object)

if ($manifest.schema -ne 1) { [void]$failures.Add("unsupported root operations schema: $($manifest.schema)") }
if ([string]$manifest.authorityState -ne 'policy-gate') { [void]$failures.Add('root operations authorityState must remain policy-gate') }
if ([string]$manifest.executionState -ne 'not-executed') { [void]$failures.Add('root operations executionState must remain not-executed') }
if ([string]$manifest.runPolicy -notmatch 'never-auto-run') { [void]$failures.Add('root operations runPolicy must forbid auto-run') }
if (($expectedRootFiles -join '|') -cne ($declaredFiles -join '|')) { [void]$failures.Add('declared root operational file set drifted') }

$evidenceChecks = 0
foreach ($relative in @($manifest.evidence)) {
    $evidenceChecks++
    $path = Join-Path $workspace ([string]$relative -replace '/', '\')
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { [void]$failures.Add("missing policy evidence: $relative") }
}
$declaredPolicyDocuments = @($manifest.policyDocuments | ForEach-Object { [string]$_.path } | Sort-Object)
if (($requiredPolicyDocuments -join '|') -cne ($declaredPolicyDocuments -join '|')) { [void]$failures.Add('policy document catalog drifted') }
foreach ($relative in $declaredPolicyDocuments) {
    $evidenceChecks++
    $path = Join-Path $workspace ($relative -replace '/', '\')
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { [void]$failures.Add("missing policy document: $relative") }
}
foreach ($file in @($manifest.files)) {
    $name = [string]$file.path
    if ($allowedClassifications -notcontains [string]$file.classification) { [void]$failures.Add("${name}: unsupported classification $($file.classification)") }
    if ([string]$file.reason -match '(?i)execute|run|deploy|flash' -and [string]$manifest.executionState -ne 'not-executed') { [void]$failures.Add("${name}: execution state drifted") }
    if (-not (Test-Path -LiteralPath (Join-Path $workspace $name) -PathType Leaf)) { [void]$failures.Add("missing root operation: $name") }
}
$annotatedSideEffects = @('export_dsdt.ps1','export_ssdt.ps1','inspect_win_mount.ps1','pull_bcd.ps1','query_acpi_devs.ps1')
foreach ($name in $annotatedSideEffects) {
    $entry = @($manifest.files | Where-Object { [string]$_.path -ceq $name })
    if ($entry.Count -ne 1 -or @($entry[0].sideEffects).Count -eq 0) { [void]$failures.Add("missing side-effect annotation: $name") }
}

if ($failures.Count -gt 0) { throw "root operations boundary failed:`n$($failures -join "`n")" }

[pscustomobject]@{
    Result = 'PASS'
    RootOperationalFiles = $declaredFiles.Count
    EvidenceChecks = $evidenceChecks
    AuthorityState = $manifest.authorityState
    ExecutionState = $manifest.executionState
    RunPolicy = 'never-auto-run'
}
