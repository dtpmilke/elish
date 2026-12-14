[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$TaskRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$Workspace = (Resolve-Path (Join-Path $TaskRoot '..\..\..')).Path
$manifest = Get-Content -LiteralPath (Join-Path $TaskRoot 'RELEASE-PROVENANCE.json') -Raw | ConvertFrom-Json
$failures = [System.Collections.Generic.List[string]]::new()
$allowed = @('selected-slice', 'release-wrapper', 'release-slice', 'release-documentation', 'derived-equivalent', 'unresolved-provenance', 'external-upstream-overlay', 'release-separate')

if ($manifest.schema -ne 1 -or [string]$manifest.releaseRoot -ne 'release') { $failures.Add('manifest schema/releaseRoot mismatch') }
$groups = @($manifest.groups)
foreach ($group in $groups) {
    if ($allowed -notcontains [string]$group.status) { $failures.Add("unknown status $($group.status): $($group.id)") }
    foreach ($relative in @($group.files) + @($group.sourceRefs)) {
        if ($relative -match '(?i)(^|[\/])(secrets|backup|work[\/]runs|work[\/]dev[\/]signed)([\/]|$)') {
            $failures.Add("forbidden path in manifest: $relative")
            continue
        }
        $absolute = Join-Path $Workspace ([string]$relative -replace '/', '\')
        if (-not (Test-Path -LiteralPath $absolute -PathType Leaf)) { $failures.Add("missing $($group.id): $relative") }
    }
}
$actualRoots = @(Get-ChildItem -LiteralPath (Join-Path $Workspace 'release') -Directory | Select-Object -ExpandProperty Name | Sort-Object)
$declaredRoots = @($groups | ForEach-Object { [string]$_.root } | Sort-Object -Unique)
foreach ($root in $actualRoots) { if ($declaredRoots -notcontains $root) { $failures.Add("release root not covered: $root") } }
foreach ($root in $declaredRoots) { if ($actualRoots -notcontains $root) { $failures.Add("manifest root missing from release: $root") } }

$equivalences = @(
    @('release/touch/nvtbb.c', 'work/dev/nvtbb-disp/nvtbb.c'),
    @('release/drivers/elishpcie/elishpcie.c', 'work/dev/elishpcie-gpio20/src/elishpcie.c'),
    @('release/drivers/elishbat/elishbat.c', 'work/dev/chg-ctl6/src/elishbat.c'),
    @('release/acpi/elish-SSDT_BT.asl', 'data/xe/elish-windows/acpi/v7/elish-SSDT_BT.asl')
)
foreach ($pair in $equivalences) {
    $left = Join-Path $Workspace $pair[0]
    $right = Join-Path $Workspace $pair[1]
    if ((Get-FileHash -LiteralPath $left -Algorithm SHA256).Hash -ne (Get-FileHash -LiteralPath $right -Algorithm SHA256).Hash) {
        $failures.Add("equivalence failed: $($pair[0]) != $($pair[1])")
    }
}

if ($failures.Count) {
    Write-Output 'Result=FAIL'
    $failures | ForEach-Object { Write-Output "Failure=$_" }
    exit 2
}
Write-Output 'Result=PASS'
Write-Output ('Groups=' + $groups.Count)
Write-Output ('ReleaseRoots=' + $actualRoots.Count)
Write-Output 'EquivalenceChecks=4'
Write-Output 'Unresolved=drivers-elishbl'
