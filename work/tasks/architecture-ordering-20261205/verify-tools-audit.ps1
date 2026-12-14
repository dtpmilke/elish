[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$taskRoot = $PSScriptRoot
$workspace = (Resolve-Path (Join-Path $taskRoot '..\..\..')).Path
$manifest = Get-Content -LiteralPath (Join-Path $taskRoot 'TOOLS-AUDIT.json') -Raw | ConvertFrom-Json
$registry = Get-Content -LiteralPath (Join-Path $taskRoot 'SOURCE-REGISTRY.json') -Raw | ConvertFrom-Json
$failures = [System.Collections.Generic.List[string]]::new()

function Resolve-WorkspacePath([string]$relative) { Join-Path $workspace ($relative -replace '/', '\') }

if ([int]$manifest.schema -ne 1) { [void]$failures.Add('unsupported schema') }
if ([string]$manifest.executionState -ne 'not-executed') { [void]$failures.Add('execution state is not not-executed') }
foreach ($tool in @($manifest.tools)) {
    if ([string]$tool.deviceExecution -ne 'not-executed') { [void]$failures.Add("$($tool.id): device execution state is unsafe") }
    foreach ($artifact in @($tool.source, $tool.output)) {
        $path = Resolve-WorkspacePath ([string]$artifact.path)
        if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { [void]$failures.Add("$($tool.id): missing $($artifact.path)"); continue }
        $item = Get-Item -LiteralPath $path
        $hash = (Get-FileHash -Algorithm SHA256 -LiteralPath $path).Hash
        if ([int64]$artifact.size -ne [int64]$item.Length) { [void]$failures.Add("$($tool.id): size drift $($artifact.path)") }
        if ([string]$artifact.sha256 -cne $hash) { [void]$failures.Add("$($tool.id): hash drift $($artifact.path)") }
    }
    $outputPath = Resolve-WorkspacePath ([string]$tool.output.path)
    $bytes = [IO.File]::ReadAllBytes($outputPath)
    if ((($bytes[0..3] | ForEach-Object { $_.ToString('X2') }) -join '') -cne [string]$tool.elf.magic) { [void]$failures.Add("$($tool.id): not ELF") }
    if ([int]$bytes[4] -ne [int]$tool.elf.class -or [int]$bytes[5] -ne [int]$tool.elf.data) { [void]$failures.Add("$($tool.id): ELF class/data drift") }
    foreach ($caller in @($tool.callers)) {
        $callerPath = Resolve-WorkspacePath ([string]$caller)
        if (-not (Test-Path -LiteralPath $callerPath -PathType Leaf)) { [void]$failures.Add("$($tool.id): missing caller $caller"); continue }
        $text = Get-Content -LiteralPath $callerPath -Raw
        if ($text -notmatch [regex]::Escape('/Volumes/elishbuild/share/tools/nbdsrv')) { [void]$failures.Add("$($tool.id): caller lost external input path $caller") }
        if ($text -notmatch '(?im)\bnbdsrv\b') { [void]$failures.Add("$($tool.id): caller lost nbdsrv invocation $caller") }
    }
    if ([string]$tool.id -eq 'tool.nvtspi') {
        $provider = Resolve-WorkspacePath ([string]$tool.provider)
        if (-not (Test-Path -LiteralPath $provider -PathType Leaf)) { [void]$failures.Add('tool.nvtspi: missing provider') }
        else {
            $providerText = Get-Content -LiteralPath $provider -Raw
            if ($providerText -notmatch 'DEVICE_NAME\s+"NVTSPI"' -or $providerText -notmatch 'proc_create') { [void]$failures.Add('tool.nvtspi: provider contract drift') }
        }
    }
}

$boundary = @($registry.modules | Where-Object { [string]$_.id -eq 'data-share-boundary' }) | Select-Object -First 1
if ($null -eq $boundary) { [void]$failures.Add('data-share-boundary module missing') }
else {
    $paths = @($boundary.paths | ForEach-Object { [string]$_.path })
    foreach ($required in @('data/share/tools','work/tasks/architecture-ordering-20261205/TOOLS-AUDIT.json','work/tasks/architecture-ordering-20261205/verify-tools-audit.ps1')) {
        if ($paths -notcontains $required) { [void]$failures.Add("registry missing tools boundary $required") }
    }
}

if ($failures.Count -gt 0) { throw "tools audit failed:`n$($failures -join "`n")" }
[pscustomobject]@{
    Result = 'PASS'
    Tools = @($manifest.tools).Count
    StaticNbdCallers = @($manifest.tools | Where-Object { $_.id -eq 'tool.nbdsrv' } | ForEach-Object { @($_.callers).Count })[0]
    NvtSpiCallersClaimed = @($manifest.tools | Where-Object { $_.id -eq 'tool.nvtspi' } | ForEach-Object { @($_.callers).Count })[0]
    ExecutionState = [string]$manifest.executionState
    LocalOutputLineage = 'unproven'
}
