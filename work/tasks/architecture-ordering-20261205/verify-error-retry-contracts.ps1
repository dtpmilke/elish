[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$taskRoot = $PSScriptRoot
$workspaceRoot = (Resolve-Path (Join-Path $taskRoot '..\..\..')).Path
$manifest = Get-Content -LiteralPath (Join-Path $taskRoot 'ERROR-RETRY-CONTRACTS.json') -Raw -Encoding UTF8 | ConvertFrom-Json
$registry = Get-Content -LiteralPath (Join-Path $taskRoot 'SOURCE-REGISTRY.json') -Raw -Encoding UTF8 | ConvertFrom-Json
$failures = [System.Collections.Generic.List[string]]::new()
$moduleIds = @($registry.modules | ForEach-Object { [string]$_.id })
$allowedStatuses = @('documented-gap','documented','unresolved')
$forbidden = '(?i)(^|[\\/])(secrets|backup|work[\\/]runs|work[\\/]dev[\\/]signed)([\\/]|$)'

if ($manifest.schema -ne 1) { throw "Unsupported error/retry contract schema: $($manifest.schema)" }
if ([string]$manifest.executionState -ne 'not-executed') { $failures.Add('executionState must remain not-executed') }
if ([string]$manifest.scopeBoundary.mode -ne 'representative-copy-with-explicit-variants') { $failures.Add('scopeBoundary mode must remain representative-copy-with-explicit-variants') }
if ([bool]$manifest.scopeBoundary.canonicalClaim) { $failures.Add('error/retry scope must not claim a canonical copy') }
$scopeInventory = [string]$manifest.scopeBoundary.inventory
if ([string]::IsNullOrWhiteSpace($scopeInventory) -or $scopeInventory -match $forbidden) { $failures.Add('scopeBoundary inventory is missing or forbidden') }
else {
    $scopeInventoryPath = Join-Path $workspaceRoot ($scopeInventory -replace '/', '\')
    if (-not (Test-Path -LiteralPath $scopeInventoryPath -PathType Leaf)) { $failures.Add("missing scopeBoundary inventory: $scopeInventory") }
    else { $scopeInventoryText = Get-Content -LiteralPath $scopeInventoryPath -Raw -Encoding UTF8 }
}
foreach ($scopePath in @($manifest.scopeBoundary.representativePaths)) {
    if ([string]::IsNullOrWhiteSpace([string]$scopePath) -or [string]$scopePath -match $forbidden) { $failures.Add("invalid representative scope path: $scopePath"); continue }
    $absoluteScopePath = Join-Path $workspaceRoot ([string]$scopePath -replace '/', '\')
    if (-not (Test-Path -LiteralPath $absoluteScopePath -PathType Leaf)) { $failures.Add("missing representative scope path: $scopePath") }
    if ($null -ne $scopeInventoryText -and -not $scopeInventoryText.Contains([string]$scopePath)) { $failures.Add("scope path missing from WLAN inventory: $scopePath") }
}
foreach ($variant in @($manifest.scopeBoundary.excludedVariants)) {
    $variantPath = [string]$variant.path
    if ([string]::IsNullOrWhiteSpace($variantPath) -or $variantPath -match $forbidden) { $failures.Add("invalid excluded scope path: $variantPath"); continue }
    $absoluteVariantPath = Join-Path $workspaceRoot ($variantPath -replace '/', '\')
    if (-not (Test-Path -LiteralPath $absoluteVariantPath -PathType Leaf)) { $failures.Add("missing excluded scope path: $variantPath") }
    if ([string]$variant.status -ne 'unresolved-variant') { $failures.Add("excluded scope path must remain unresolved-variant: $variantPath") }
    if ($null -ne $scopeInventoryText -and -not $scopeInventoryText.Contains($variantPath)) { $failures.Add("excluded scope path missing from WLAN inventory: $variantPath") }
}
foreach ($module in @($manifest.modules)) { if ($moduleIds -notcontains [string]$module) { $failures.Add("unknown module: $module") } }
foreach ($contract in @($manifest.contracts)) {
    if ($allowedStatuses -notcontains [string]$contract.status) { $failures.Add("unknown status: $($contract.status)") }
    if ($moduleIds -notcontains [string]$contract.from) { $failures.Add("unknown from module: $($contract.from)") }
    if ($moduleIds -notcontains [string]$contract.to) { $failures.Add("unknown to module: $($contract.to)") }
    if ([string]::IsNullOrWhiteSpace([string]$contract.operation)) { $failures.Add("missing operation: $($contract.id)") }
    if ($null -eq $contract.retry) { $failures.Add("missing retry policy: $($contract.id)") }
    if (@($contract.assertions).Count -eq 0) { $failures.Add("missing assertions: $($contract.id)") }
    if ($null -eq $contract.exitCodePolicy -or $null -eq $contract.rollback) { $failures.Add("missing error/rollback policy: $($contract.id)") }
    foreach ($relative in @($contract.evidence) + @($contract.assertions | ForEach-Object { $_.path })) {
        if ([string]::IsNullOrWhiteSpace([string]$relative)) { continue }
        if ([string]$relative -match $forbidden) { $failures.Add("forbidden evidence: $relative"); continue }
        $absolute = Join-Path $workspaceRoot ([string]$relative -replace '/', '\')
        if (-not (Test-Path -LiteralPath $absolute -PathType Leaf)) { $failures.Add("missing evidence: $relative") }
    }
    foreach ($assertion in @($contract.assertions)) {
        $absolute = Join-Path $workspaceRoot ([string]$assertion.path -replace '/', '\')
        if (-not (Test-Path -LiteralPath $absolute -PathType Leaf)) { continue }
        $allLines = @(Get-Content -LiteralPath $absolute -Encoding UTF8)
        $assertionText = $allLines -join "`n"
        if ($assertion.PSObject.Properties.Name -contains 'lines') {
            $lineSpec = [string]$assertion.lines
            if ($lineSpec -notmatch '^\d+(?:-\d+)?$') { $failures.Add("invalid assertion line range $($contract.id): $($assertion.path): $lineSpec"); continue }
            $parts = $lineSpec -split '-'
            $start = [int]$parts[0]
            $end = if ($parts.Count -eq 2) { [int]$parts[1] } else { $start }
            if ($start -lt 1 -or $end -lt $start -or $end -gt $allLines.Count) { $failures.Add("assertion line range out of bounds $($contract.id): $($assertion.path): $lineSpec"); continue }
            $assertionText = @($allLines[($start - 1)..($end - 1)]) -join "`n"
        }
        $hasPositive = $assertion.PSObject.Properties.Name -contains 'contains'
        $hasNegative = $assertion.PSObject.Properties.Name -contains 'notContains'
        if (-not $hasPositive -and -not $hasNegative) { $failures.Add("assertion has no contains/notContains predicate: $($contract.id): $($assertion.path)"); continue }
        if ($hasPositive -and -not $assertionText.Contains([string]$assertion.contains)) { $failures.Add("assertion failed $($contract.id): $($assertion.path) lines $($assertion.lines) contains '$($assertion.contains)'") }
        if ($hasNegative -and $assertionText.Contains([string]$assertion.notContains)) { $failures.Add("negative assertion failed $($contract.id): $($assertion.path) lines $($assertion.lines) contains '$($assertion.notContains)'") }
    }
}
if (@($manifest.contracts | ForEach-Object { [string]$_.id } | Group-Object | Where-Object Count -gt 1).Count -gt 0) { $failures.Add('duplicate contract id') }
if ($failures.Count -gt 0) { throw "error/retry contract audit failed:`n$($failures -join "`n")" }

[pscustomobject]@{
    Result = 'PASS'
    Contracts = @($manifest.contracts).Count
    Modules = @($manifest.modules).Count
    DocumentedGaps = @($manifest.contracts | Where-Object status -eq 'documented-gap').Count
    ProductDecisions = @($manifest.productDecisions).Count
    ExecutionState = $manifest.executionState
    Scope = 'offline-static-error-retry-rollback'
}
