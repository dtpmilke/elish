[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$taskRoot = $PSScriptRoot
$workspaceRoot = (Resolve-Path (Join-Path $taskRoot '..\..\..')).Path
$registryPath = Join-Path $taskRoot 'SOURCE-REGISTRY.json'
$decisionPath = Join-Path $taskRoot 'OPEN-DECISIONS.md'
$registry = Get-Content -LiteralPath $registryPath -Raw | ConvertFrom-Json
$decisions = Get-Content -LiteralPath $decisionPath -Raw

$requiredStates = @('unresolved', 'candidate-unresolved', 'active-investigation', 'external')
$allowedDecisionStatuses = $requiredStates
$missing = [System.Collections.Generic.List[string]]::new()
$checked = 0
$statusChecked = 0
$evidenceChecked = 0
$forbidden = '(?i)(^|[\/])(secrets|backup|work[\/]runs|work[\/]dev[\/]signed)([\/]|$)'
function Test-ContainedPath([string]$base, [string]$relative) {
    $basePrefix = ([System.IO.Path]::GetFullPath($base)).TrimEnd('\') + '\'
    $candidate = [System.IO.Path]::GetFullPath((Join-Path $base ($relative -replace '/', '\')))
    return $candidate.StartsWith($basePrefix, [System.StringComparison]::OrdinalIgnoreCase)
}

foreach ($module in $registry.modules) {
    if ($requiredStates -notcontains [string]$module.authorityState) { continue }
    $checked++
    $heading = "(?m)^##\s+$([regex]::Escape([string]$module.id))\s*$"
    $headingMatches = [regex]::Matches($decisions, $heading)
    if ($headingMatches.Count -eq 0) {
        $missing.Add("$($module.id): missing decision heading")
        continue
    }
    if ($headingMatches.Count -ne 1) {
        $missing.Add("$($module.id): decision heading must be unique")
        continue
    }
    $section = [regex]::Match($decisions, "$heading(?s)(.*?)(?=^##\s+|\z)").Value
    $statusMatch = [regex]::Match($section, '(?im)^-\s+Status:\s*`?([^`;\r\n]+)')
    if (-not $statusMatch.Success -or $allowedDecisionStatuses -notcontains $statusMatch.Groups[1].Value.Trim()) {
        $missing.Add("$($module.id): decision section has unsupported or empty Status")
    } else {
        $statusChecked++
    }
    foreach ($field in @('Evidence', 'Question', 'Safe next step')) {
        if ($section -notmatch "(?im)^-\s+$([regex]::Escape($field)):\s*\S") {
            $missing.Add("$($module.id): decision section must contain non-empty $field")
        }
    }
    $evidenceBlock = [regex]::Match($section, '(?ms)^-\s+Evidence:(.*?)(?=^-\s+Question:)').Groups[1].Value
    $evidenceTokens = @([regex]::Matches($evidenceBlock, '`([^`]+)`') | ForEach-Object { $_.Groups[1].Value })
    foreach ($evidenceToken in $evidenceTokens) {
        $evidenceChecked++
        $relativeEvidence = ([string]$evidenceToken -replace '\\', '/')
        $base = if ($relativeEvidence -match '^(?:work|data|release|docs)/') { $workspaceRoot } else { $taskRoot }
        if ($relativeEvidence -match $forbidden) {
            $missing.Add("$($module.id): forbidden evidence path $relativeEvidence")
            continue
        }
        if (-not (Test-ContainedPath $base $relativeEvidence)) {
            $missing.Add("$($module.id): evidence path escapes base $relativeEvidence")
            continue
        }
        if (-not (Test-Path -LiteralPath (Join-Path $base ($relativeEvidence -replace '/', '\')))) {
            $missing.Add("$($module.id): missing evidence path $relativeEvidence")
        }
    }
}

if ($missing.Count -gt 0) {
    throw "Open-decision coverage failed:`n$($missing -join "`n")"
}

[pscustomobject]@{
    Result = 'PASS'
    RequiredModules = $checked
    StatusChecks = $statusChecked
    EvidenceChecks = $evidenceChecked
    DecisionFile = $decisionPath
    Scope = 'unresolved-candidate-active-external-only'
}
