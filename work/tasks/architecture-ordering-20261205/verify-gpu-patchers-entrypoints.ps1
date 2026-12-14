[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$TaskRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$Workspace = (Resolve-Path (Join-Path $TaskRoot '..\..\..')).Path
$manifest = Get-Content -LiteralPath (Join-Path $TaskRoot 'GPU-PATCHERS-ENTRYPOINTS.json') -Raw | ConvertFrom-Json
$failures = [System.Collections.Generic.List[string]]::new()
$allowed = @('active-offline-patcher', 'reference-patcher')

if ($manifest.schema -ne 1 -or [string]$manifest.module -ne 'gpu-patchers') { $failures.Add('manifest schema/module mismatch') }
foreach ($group in $manifest.groups) {
    if ($allowed -notcontains [string]$group.status) { $failures.Add("unknown status $($group.status): $($group.id)") }
    foreach ($relative in @($group.files) + @($group.evidence)) {
        if ($relative -match '(?i)(^|[\/])(secrets|backup|work[\/]runs|work[\/]dev[\/]signed)([\/]|$)') {
            $failures.Add("forbidden path in manifest: $relative")
            continue
        }
        $absolute = Join-Path $Workspace ([string]$relative -replace '/', '\')
        if (-not (Test-Path -LiteralPath $absolute -PathType Leaf)) { $failures.Add("missing $($group.id): $relative") }
    }
}
$master = Get-Content -LiteralPath (Join-Path $Workspace 'work\dev\release-patchers\REPORT.md') -Raw
foreach ($name in @('qcdx', 'qcpep', 'dsdt', 'qcwlan', 'BT')) {
    if ($master -notmatch [regex]::Escape($name)) { $failures.Add("master report missing family: $name") }
}

if ($failures.Count) {
    Write-Output 'Result=FAIL'
    $failures | ForEach-Object { Write-Output "Failure=$_" }
    exit 2
}
Write-Output 'Result=PASS'
Write-Output ('Groups=' + @($manifest.groups).Count)
Write-Output 'MasterReportCoverage=PASS'
Write-Output 'DeviceOrSigningScope=EXCLUDED'
