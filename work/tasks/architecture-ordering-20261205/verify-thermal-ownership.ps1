[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$taskRoot = $PSScriptRoot
$workspaceRoot = (Resolve-Path (Join-Path $taskRoot '..\..\..')).Path
$manifest = Get-Content -LiteralPath (Join-Path $taskRoot 'THERMAL-OWNERSHIP.json') -Raw -Encoding UTF8 | ConvertFrom-Json
$problems = [System.Collections.Generic.List[string]]::new()
$registry = Get-Content -LiteralPath (Join-Path $taskRoot 'SOURCE-REGISTRY.json') -Raw -Encoding UTF8 | ConvertFrom-Json
$moduleIds = @($registry.modules | ForEach-Object { [string]$_.id })
$forbidden = '(?i)(^|[\/])(secrets|backup|work[\/]runs|work[\/]dev[\/]signed)([\/]|$)'

if ($manifest.schema -ne 1) { throw "Unsupported thermal ownership schema: $($manifest.schema)" }
if ([string]$manifest.writerSet.resource -ne 'EPSS +0x320') { [void]$problems.Add('writerSet resource must remain EPSS +0x320') }
if ([int]$manifest.writerSet.maxConcurrentWriters -ne 1) { [void]$problems.Add('writerSet maxConcurrentWriters must remain 1') }
if ([string]$manifest.writerSet.status -ne 'unresolved') { [void]$problems.Add('writerSet status must remain unresolved') }
$writerIds = @{}
foreach ($writer in @($manifest.writerSet.writers)) {
    $writerId = [string]$writer.id
    $writerPath = [string]$writer.path
    if ([string]::IsNullOrWhiteSpace($writerId) -or $writerIds.ContainsKey($writerId)) { [void]$problems.Add("duplicate/empty writer id: $writerId") } else { $writerIds[$writerId] = $true }
    if ($moduleIds -notcontains [string]$writer.module) { [void]$problems.Add("writer module not in registry: $($writer.module)") }
    if ($writerPath -match $forbidden) { [void]$problems.Add("forbidden writer path: $writerPath"); continue }
    $writerAbsolute = Join-Path $workspaceRoot ($writerPath -replace '/', '\')
    if (-not (Test-Path -LiteralPath $writerAbsolute -PathType Leaf)) { [void]$problems.Add("missing writer path: $writerPath"); continue }
    $writerContent = Get-Content -LiteralPath $writerAbsolute -Raw -Encoding UTF8
    foreach ($required in @($writer.requiredText)) {
        if (-not $writerContent.Contains([string]$required)) { [void]$problems.Add("${writerId}: missing required text '$required'") }
    }
}
if (@($manifest.writerSet.writers | ForEach-Object { [string]$_.phase } | Sort-Object -Unique).Count -lt 2) { [void]$problems.Add('writerSet must cover UEFI and Windows phases') }
if ([string]$manifest.phaseHandoff.from -ne 'uefi.epssperfdxe' -or [string]$manifest.phaseHandoff.event -ne 'ExitBootServices' -or [string]$manifest.phaseHandoff.toPhase -ne 'windows') { [void]$problems.Add('phaseHandoff must describe UEFI ExitBootServices to Windows') }
if ([string]$manifest.phaseHandoff.status -ne 'unresolved') { [void]$problems.Add('phaseHandoff status must remain unresolved') }
foreach ($relative in @($manifest.phaseHandoff.evidence)) {
    if ([string]$relative -match $forbidden) { [void]$problems.Add("forbidden handoff evidence: $relative"); continue }
    if (-not (Test-Path -LiteralPath (Join-Path $workspaceRoot ([string]$relative -replace '/', '\')) -PathType Leaf)) { [void]$problems.Add("missing handoff evidence: $relative") }
}
foreach ($guard in @($manifest.guards)) {
    $path = Join-Path $workspaceRoot ([string]$guard.path -replace '/', '\')
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { [void]$problems.Add("missing guard path: $($guard.path)"); continue }
    $content = Get-Content -LiteralPath $path -Raw -Encoding UTF8
    foreach ($required in @($guard.requiredText)) {
        if (-not $content.Contains([string]$required)) { [void]$problems.Add("$($guard.id): missing required text '$required'") }
    }
}
if ([string]$manifest.executionPolicy.state -ne 'not-executed') {
    [void]$problems.Add('execution policy must remain not-executed')
}
foreach ($relative in @($manifest.executionPolicy.paths)) {
    $path = Join-Path $workspaceRoot ([string]$relative -replace '/', '\')
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { [void]$problems.Add("execution-policy path missing: $relative") }
}

if ($problems.Count -gt 0) { throw "thermal ownership gate failed:`n$($problems -join "`n")" }

[pscustomobject]@{
    Result = 'PASS'
    Module = $manifest.module
    Guards = @($manifest.guards).Count
    GuardedTexts = @($manifest.guards | ForEach-Object { $_.requiredText } ).Count
    Writers = @($manifest.writerSet.writers).Count
    MaxConcurrentWriters = $manifest.writerSet.maxConcurrentWriters
    PhaseHandoff = $manifest.phaseHandoff.status
    ExecutionPolicy = $manifest.executionPolicy.state
    Scope = $manifest.scope
}
