[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$taskRoot = $PSScriptRoot
$workspaceRoot = (Resolve-Path (Join-Path $taskRoot '..\..\..')).Path
$manifest = Get-Content -LiteralPath (Join-Path $taskRoot 'QCPEP-LPI-AUDIT.json') -Raw | ConvertFrom-Json
$problems = [System.Collections.Generic.List[string]]::new()
$forbidden = '(?i)(^|[\\/])(secrets|backup|work[\\/]runs|work[\\/]dev[\\/]signed)([\\/]|$)'

function Check-File([string]$relative) {
    if ($relative -match $forbidden) { [void]$problems.Add("forbidden path: $relative"); return $null }
    $absolute = Join-Path $workspaceRoot ($relative -replace '/', '\')
    if (-not (Test-Path -LiteralPath $absolute -PathType Leaf)) { [void]$problems.Add("missing: $relative"); return $null }
    return $absolute
}

if ($manifest.schema -ne 1 -or [string]$manifest.module -ne 'platform.qcpep-patcher') { [void]$problems.Add('manifest schema/module mismatch') }
if ([string]$manifest.variant -ne 'qcpep-lpi') { [void]$problems.Add('variant mismatch') }
if ([string]$manifest.authorityState -ne 'active-investigation') { [void]$problems.Add('authority must remain active-investigation') }
if ([string]$manifest.callerStatus -ne 'no-runtime-caller-claimed') { [void]$problems.Add('caller status must remain non-runtime') }

$inputPath = Check-File ([string]$manifest.input.path)
if ($inputPath) {
    $item = Get-Item -LiteralPath $inputPath
    if ($item.Length -ne [int64]$manifest.input.size) { [void]$problems.Add('input size mismatch') }
    if ((Get-FileHash -LiteralPath $inputPath -Algorithm SHA1).Hash -ne [string]$manifest.input.sha1) { [void]$problems.Add('input SHA1 mismatch') }
}

foreach ($output in @($manifest.outputs)) {
    $path = Check-File ([string]$output.path)
    if ($path) {
        $item = Get-Item -LiteralPath $path
        if ($item.Length -ne [int64]$output.size) { [void]$problems.Add("$($output.id): size mismatch") }
        if ((Get-FileHash -LiteralPath $path -Algorithm SHA1).Hash -ne [string]$output.sha1) { [void]$problems.Add("$($output.id): SHA1 mismatch") }
    }
    if ($output.id -eq 'gated' -and [string]$output.selection -ne 'only-offline-candidate') { [void]$problems.Add('gated output selection changed') }
    if ($output.id -eq 'literal' -and [string]$output.selection -ne 'comparison-only') { [void]$problems.Add('literal output must remain comparison-only') }
}

$metadataPath = Check-File ([string]$manifest.patchMetadata.path)
if ($metadataPath) {
    $metadata = Get-Content -LiteralPath $metadataPath -Raw | ConvertFrom-Json
    if ([string]$metadata.source_sha1 -ne [string]$manifest.patchMetadata.sourceSha1) { [void]$problems.Add('patch metadata source SHA1 mismatch') }
    if ([string]$metadata.output_sha1 -ne [string]$manifest.patchMetadata.outputSha1) { [void]$problems.Add('patch metadata output SHA1 mismatch') }
    if ([bool]$metadata.gate_01 -ne [bool]$manifest.patchMetadata.gate01) { [void]$problems.Add('patch metadata gate01 mismatch') }
}

if ([string]$manifest.executionPolicy.state -ne 'not-executed') { [void]$problems.Add('execution policy must remain not-executed') }
foreach ($relative in @($manifest.executionPolicy.paths)) { [void](Check-File ([string]$relative)) }

if ($problems.Count -gt 0) { throw "qcpep-lpi audit failed:`n$($problems -join "`n")" }

[pscustomobject]@{
    Result = 'PASS'
    Module = $manifest.module
    Variant = $manifest.variant
    InputSHA1 = $manifest.input.sha1
    GatedOutputSHA1 = @($manifest.outputs | Where-Object id -eq 'gated').sha1
    LiteralOutput = @($manifest.outputs | Where-Object id -eq 'literal').selection
    RuntimeCallers = @($manifest.callers.runtime).Count
    ExecutionPolicy = $manifest.executionPolicy.state
}
