[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$taskRoot = $PSScriptRoot
$workspaceRoot = (Resolve-Path (Join-Path $taskRoot '..\..\..')).Path
$manifest = Get-Content -LiteralPath (Join-Path $taskRoot 'WIRELESS-CALLERS.json') -Raw | ConvertFrom-Json
$failures = [System.Collections.Generic.List[string]]::new()

if ($manifest.schema -ne 1) { throw "Unsupported wireless caller schema: $($manifest.schema)" }
if ([string]$manifest.module -ne 'driver.wlan') { $failures.Add('wireless caller module must be driver.wlan') }
foreach ($group in @($manifest.groups)) {
    if ([string]::IsNullOrWhiteSpace([string]$group.id)) { $failures.Add('caller group has no id') }
    if (@($group.callers).Count -eq 0) { $failures.Add("caller group has no caller: $($group.id)") }
    foreach ($relative in @($group.files) + @($group.callers) + @($group.evidence) + @($group.assertions | ForEach-Object { $_.path })) {
        $absolute = Join-Path $workspaceRoot ([string]$relative -replace '/', '\')
        if (-not (Test-Path -LiteralPath $absolute -PathType Leaf)) { $failures.Add("missing $($group.id): $relative") }
    }
    foreach ($assertion in @($group.assertions)) {
        $absolute = Join-Path $workspaceRoot ([string]$assertion.path -replace '/', '\')
        if (Test-Path -LiteralPath $absolute -PathType Leaf) {
            $content = Get-Content -LiteralPath $absolute -Raw
            if (-not $content.Contains([string]$assertion.contains)) {
                $failures.Add("assertion missing $($group.id): $($assertion.path) contains '$($assertion.contains)'")
            }
        }
    }
}
if (@($manifest.groups | Group-Object id | Where-Object Count -gt 1).Count -gt 0) { $failures.Add('duplicate wireless caller group id') }
if ($failures.Count -gt 0) { throw "wireless caller audit failed:`n$($failures -join "`n")" }

[pscustomobject]@{
    Result = 'PASS'
    Module = $manifest.module
    Groups = @($manifest.groups).Count
    CallerPaths = @($manifest.groups.callers | ForEach-Object { $_ }).Count
    Scope = 'offline-static-assertions'
}
