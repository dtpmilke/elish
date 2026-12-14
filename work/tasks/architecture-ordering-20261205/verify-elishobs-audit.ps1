[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$taskRoot = $PSScriptRoot
$workspaceRoot = (Resolve-Path (Join-Path $taskRoot '..\..\..')).Path
$manifest = Get-Content -LiteralPath (Join-Path $taskRoot 'ELISHOBS-AUDIT.json') -Raw | ConvertFrom-Json
$problems = [System.Collections.Generic.List[string]]::new()
$forbidden = '(?i)(^|[\\/])(secrets|backup|work[\\/]runs|work[\\/]dev[\\/]signed)([\\/]|$)'

if ($manifest.schema -ne 1 -or [string]$manifest.module -ne 'driver.elishobs') {
    [void]$problems.Add('manifest schema/module mismatch')
}
if ([string]$manifest.callerStatus -ne 'unproven-no-runtime-consumer-claimed') {
    [void]$problems.Add('callerStatus must not claim proven runtime absence')
}

foreach ($entry in @($manifest.entries)) {
    if ([string]$entry.executionState -ne 'not-executed') {
        [void]$problems.Add("$($entry.id): executionState must remain not-executed")
    }
    $paths = @($entry.files) + @($entry.callers) + @($entry.references) + @($entry.evidence)
    foreach ($relative in @($paths | Where-Object { -not [string]::IsNullOrWhiteSpace([string]$_) })) {
        if ([string]$relative -match $forbidden) {
            [void]$problems.Add("forbidden path: $relative")
            continue
        }
        $absolute = Join-Path $workspaceRoot ([string]$relative -replace '/', '\')
        if (-not (Test-Path -LiteralPath $absolute -PathType Leaf)) {
            [void]$problems.Add("missing $($entry.id): $relative")
        }
    }
}

if ([string]$manifest.executionPolicy.state -ne 'not-executed') {
    [void]$problems.Add('execution policy must remain not-executed')
}
foreach ($relative in @($manifest.executionPolicy.paths)) {
    $absolute = Join-Path $workspaceRoot ([string]$relative -replace '/', '\')
    if (-not (Test-Path -LiteralPath $absolute -PathType Leaf)) {
        [void]$problems.Add("execution-policy path missing: $relative")
    }
}

if ($problems.Count -gt 0) { throw "elishobs audit failed:`n$($problems -join "`n")" }

[pscustomobject]@{
    Result = 'PASS'
    Module = $manifest.module
    Entries = @($manifest.entries).Count
    ClaimedCallers = @($manifest.entries | ForEach-Object { $_.callers } | Where-Object { $_ }).Count
    CallerStatus = $manifest.callerStatus
    ExecutionPolicy = $manifest.executionPolicy.state
}
