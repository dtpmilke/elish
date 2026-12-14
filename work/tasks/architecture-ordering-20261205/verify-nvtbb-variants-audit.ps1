[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$taskRoot = $PSScriptRoot
$workspaceRoot = (Resolve-Path (Join-Path $taskRoot '..\..\..')).Path
$manifest = Get-Content -LiteralPath (Join-Path $taskRoot 'NVTBB-VARIANTS-AUDIT.json') -Raw | ConvertFrom-Json
$problems = [System.Collections.Generic.List[string]]::new()
$forbidden = '(?i)(^|[\\/])(secrets|backup|work[\\/]runs|work[\\/]dev[\\/]signed)([\\/]|$)'

function Check-Hash([object]$spec, [string]$label) {
    $relative = [string]$spec.path
    if ($relative -match $forbidden) { [void]$problems.Add("${label}: forbidden path"); return }
    $absolute = Join-Path $workspaceRoot ($relative -replace '/', '\')
    if (-not (Test-Path -LiteralPath $absolute -PathType Leaf)) { [void]$problems.Add("${label}: missing"); return }
    $item = Get-Item -LiteralPath $absolute
    if ($item.Length -ne [int64]$spec.size -and $null -ne $spec.size) { [void]$problems.Add("${label}: size mismatch") }
    if ((Get-FileHash -LiteralPath $absolute -Algorithm SHA1).Hash -ne [string]$spec.sha1) { [void]$problems.Add("${label}: SHA1 mismatch") }
    if ($label -like '*build') {
        $content = Get-Content -LiteralPath $absolute -Raw
        foreach ($flag in @($spec.requiredFlags)) { if (-not $content.Contains([string]$flag)) { [void]$problems.Add("${label}: missing required flag $flag") } }
    }
}

if ($manifest.schema -ne 1 -or [string]$manifest.module -ne 'driver.touch') { [void]$problems.Add('manifest schema/module mismatch') }
foreach ($variant in @($manifest.variants)) {
    if ([string]$variant.status -ne 'active-variant-not-executed') { [void]$problems.Add("$($variant.id): status changed") }
    if ([string]$variant.executionState -ne 'not-executed') { [void]$problems.Add("$($variant.id): executionState changed") }
    if (@($variant.callers).Count -ne 0) { [void]$problems.Add("$($variant.id): unproven caller must remain empty") }
    Check-Hash $variant.source "$($variant.id) source"
    Check-Hash $variant.stubs "$($variant.id) stubs"
    Check-Hash $variant.build "$($variant.id) build"
    Check-Hash $variant.output "$($variant.id) output"
}

if ($problems.Count -gt 0) { throw "nvtbb variants audit failed:`n$($problems -join "`n")" }

[pscustomobject]@{
    Result = 'PASS'
    Module = $manifest.module
    Variants = @($manifest.variants).Count
    RuntimeCallers = (@($manifest.variants | ForEach-Object { $_.callers }) | Where-Object { $_ }).Count
    ExecutionState = (@($manifest.variants | ForEach-Object { $_.executionState } | Select-Object -Unique) -join ',')
}
