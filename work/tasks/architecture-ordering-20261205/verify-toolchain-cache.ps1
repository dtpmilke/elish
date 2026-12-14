[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$taskRoot = $PSScriptRoot
$workspaceRoot = (Resolve-Path (Join-Path $taskRoot '..\..\..')).Path
$manifest = Get-Content -LiteralPath (Join-Path $taskRoot 'TOOLCHAIN-CACHE.json') -Raw | ConvertFrom-Json
$problems = [System.Collections.Generic.List[string]]::new()

if ($manifest.schema -ne 2) { [void]$problems.Add("unsupported schema: $($manifest.schema)") }
if ([string]$manifest.migrationState -ne 'migrated-recoverable') { [void]$problems.Add('migration state must be migrated-recoverable') }
if ([string]$manifest.buildExecutionState -ne 'not-executed') { [void]$problems.Add('build execution state must remain not-executed') }
if ([string]$manifest.deviceExecutionState -ne 'not-executed') { [void]$problems.Add('device execution state must remain not-executed') }
$retained = Join-Path $workspaceRoot ($manifest.retainedCanonicalCache -replace '/', '\')
$quarantine = Join-Path $workspaceRoot ($manifest.quarantinedDuplicateCache -replace '/', '\')
$removed = Join-Path $workspaceRoot ($manifest.removedActivePath -replace '/', '\')
$scriptPath = Join-Path $workspaceRoot ($manifest.reconstructionScript -replace '/', '\')
foreach ($p in @($retained,$quarantine,$scriptPath)) { if (-not (Test-Path -LiteralPath $p)) { [void]$problems.Add("missing required path: $p") } }
if (Test-Path -LiteralPath $removed) { [void]$problems.Add("removed active cache path still exists: $removed") }
foreach ($relative in @($manifest.sourceInputs)) { if (-not (Test-Path -LiteralPath (Join-Path $workspaceRoot ($relative -replace '/', '\')) -PathType Leaf)) { [void]$problems.Add("missing source input: $relative") } }

$headerContract = $manifest.headerContract
if ($null -eq $headerContract -or [string]::IsNullOrWhiteSpace([string]$headerContract.relativePath) -or [string]::IsNullOrWhiteSpace([string]$headerContract.sha1)) {
    [void]$problems.Add('header contract is missing relativePath or sha1')
} else {
    $retainedHeader = Join-Path $retained ($headerContract.relativePath -replace '/', '\')
    $quarantineHeader = Join-Path $quarantine ($headerContract.relativePath -replace '/', '\')
    foreach ($p in @($retainedHeader,$quarantineHeader)) { if (-not (Test-Path -LiteralPath $p -PathType Leaf)) { [void]$problems.Add("missing contracted header: $p") } }
    if (Test-Path -LiteralPath $retainedHeader -PathType Leaf) {
        $retainedHeaderSha1 = (Get-FileHash -Algorithm SHA1 -LiteralPath $retainedHeader).Hash.ToLowerInvariant()
        if ($retainedHeaderSha1 -ne ([string]$headerContract.sha1).ToLowerInvariant()) { [void]$problems.Add("retained header SHA1 mismatch: $retainedHeaderSha1") }
        $headerText = Get-Content -LiteralPath $retainedHeader -Raw
        foreach ($marker in @('DXGK_PRESENTATIONCAPS','SupportKernelModeCommandBuffer','DXGK_DRIVERCAPS','PresentationCaps')) {
            if ($headerText -notmatch [regex]::Escape($marker)) { [void]$problems.Add("header structural marker missing: $marker") }
        }
    }
    if (Test-Path -LiteralPath $quarantineHeader -PathType Leaf) {
        $quarantineHeaderSha1 = (Get-FileHash -Algorithm SHA1 -LiteralPath $quarantineHeader).Hash.ToLowerInvariant()
        if ($quarantineHeaderSha1 -ne ([string]$headerContract.sha1).ToLowerInvariant()) { [void]$problems.Add("quarantine header SHA1 mismatch: $quarantineHeaderSha1") }
    }
}

if ((Test-Path -LiteralPath $retained) -and (Test-Path -LiteralPath $quarantine)) {
    $retainedFiles = @(Get-ChildItem -LiteralPath $retained -File -Recurse | ForEach-Object { $_.FullName.Substring($retained.Length + 1) } | Sort-Object)
    $quarantineFiles = @(Get-ChildItem -LiteralPath $quarantine -File -Recurse | ForEach-Object { $_.FullName.Substring($quarantine.Length + 1) } | Sort-Object)
    if (($retainedFiles -join '|') -ne ($quarantineFiles -join '|')) { [void]$problems.Add('retained and quarantined file lists differ') }
    else {
        for ($i = 0; $i -lt $retainedFiles.Count; $i++) {
            $leftHash = (Get-FileHash -Algorithm SHA256 -LiteralPath (Join-Path $retained $retainedFiles[$i])).Hash
            $rightHash = (Get-FileHash -Algorithm SHA256 -LiteralPath (Join-Path $quarantine $quarantineFiles[$i])).Hash
            if ($leftHash -ne $rightHash) { [void]$problems.Add("cache hash differs: $($retainedFiles[$i])"); break }
        }
    }
}

$scriptText = Get-Content -LiteralPath $scriptPath -Raw
foreach ($requiredText in @('if (-not (Test-Path -LiteralPath (Join-Path $W "Lib\$V\km\ARM64\ntoskrnl.lib")))','microsoft.windows.wdk.arm64.10.0.28000.2526.nupkg','microsoft.windows.sdk.cpp.10.0.28000.2957.nupkg','Extract-Prefix')) {
    if ($scriptText -notlike "*$requiredText*") { [void]$problems.Add("reconstruction script missing guard text: $requiredText") }
}
if ($problems.Count -gt 0) { throw "toolchain cache gate failed:`n$($problems -join "`n")" }

[pscustomobject]@{
    Result = 'PASS'
    RetainedCache = $manifest.retainedCanonicalCache
    QuarantineCache = $manifest.quarantinedDuplicateCache
    ActiveDuplicateRemoved = $true
    SourceInputs = @($manifest.sourceInputs).Count
    Equivalence = 'PASS'
    HeaderSha1 = $manifest.headerContract.sha1
    MigrationState = $manifest.migrationState
    BuildExecutionState = $manifest.buildExecutionState
    DeviceExecutionState = $manifest.deviceExecutionState
}
