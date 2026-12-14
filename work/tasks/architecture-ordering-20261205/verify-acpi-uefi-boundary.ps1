[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$TaskRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$Workspace = (Resolve-Path (Join-Path $TaskRoot '..\..\..')).Path
$manifest = Get-Content -LiteralPath (Join-Path $TaskRoot 'ACPI-UEFI-BOUNDARY.json') -Raw | ConvertFrom-Json
$failures = [System.Collections.Generic.List[string]]::new()
$allowed = @('broad-source', 'release-slice', 'local-shadow', 'external-authority')

if ($manifest.schema -ne 1 -or [string]$manifest.authority -ne 'external-wsl-mu-silicium') { $failures.Add('manifest authority/schema mismatch') }
foreach ($group in $manifest.groups) {
    if ($allowed -notcontains [string]$group.status) { $failures.Add("unknown status $($group.status): $($group.id)") }
    foreach ($relative in @($group.files) + @($group.evidence)) {
        $absolute = Join-Path $Workspace ([string]$relative -replace '/', '\')
        if (-not (Test-Path -LiteralPath $absolute -PathType Leaf)) { $failures.Add("missing $($group.id): $relative") }
    }
}

$sourceRoot = Join-Path $Workspace 'data\xe\elish-src'
$windowsRoot = Join-Path $Workspace 'data\xe\elish-windows\uefi'
$roots = @('Platforms', 'Silicium-ACPI', 'Resources\Configs', 'Resources\DTBs', 'dxe', 'patches', 'tools')
$mapA = @{}
$mapB = @{}
foreach ($root in $roots) {
    $left = Join-Path $sourceRoot $root
    if (Test-Path -LiteralPath $left) {
        Get-ChildItem -LiteralPath $left -File -Recurse |
            Where-Object { $_.Extension -notin @('.efi','.dtb','.bin','.img','.bmp','.xml','.cfg','.provision') } |
            ForEach-Object { $mapA[$_.FullName.Substring($sourceRoot.Length + 1)] = (Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256).Hash }
    }
    $right = Join-Path $windowsRoot $root
    if (Test-Path -LiteralPath $right) {
        Get-ChildItem -LiteralPath $right -File -Recurse |
            Where-Object { $_.Extension -notin @('.efi','.dtb','.bin','.img','.bmp','.xml','.cfg','.provision') } |
            ForEach-Object { $mapB[$_.FullName.Substring($windowsRoot.Length + 1)] = (Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256).Hash }
    }
}
$common = @($mapA.Keys | Where-Object { $mapB.ContainsKey($_) })
$different = @($common | Where-Object { $mapA[$_] -ne $mapB[$_] })
$same = @($common | Where-Object { $mapA[$_] -eq $mapB[$_] })
$onlyWindows = @($mapB.Keys | Where-Object { -not $mapA.ContainsKey($_) })
if ($different.Count -ne 0) { $failures.Add("UEFI common files differ: $($different.Count)") }
if ($same.Count -eq 0 -or $onlyWindows.Count -eq 0) { $failures.Add('UEFI subset/superset evidence is empty') }

$releaseBt = Join-Path $Workspace 'release\acpi\elish-SSDT_BT.asl'
$treeBt = Join-Path $Workspace 'data\xe\elish-windows\acpi\v7\elish-SSDT_BT.asl'
if ((Get-FileHash -LiteralPath $releaseBt -Algorithm SHA256).Hash -ne (Get-FileHash -LiteralPath $treeBt -Algorithm SHA256).Hash) {
    $failures.Add('release BT SSDT does not match v7 source')
}

if ($failures.Count) {
    Write-Output 'Result=FAIL'
    $failures | ForEach-Object { Write-Output "Failure=$_" }
    exit 2
}
Write-Output 'Result=PASS'
Write-Output ('UefiCommon=' + $common.Count)
Write-Output ('UefiSame=' + $same.Count)
Write-Output ('UefiExtraWindows=' + $onlyWindows.Count)
Write-Output 'ReleaseBtEquivalence=PASS'
Write-Output 'Authority=external-wsl-mu-silicium'
