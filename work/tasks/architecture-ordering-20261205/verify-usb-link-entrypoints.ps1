[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$TaskRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$Workspace = (Resolve-Path (Join-Path $TaskRoot '..\..\..')).Path
$ManifestPath = Join-Path $TaskRoot 'USB-LINK-ENTRYPOINTS.json'
$manifest = Get-Content -LiteralPath $ManifestPath -Raw | ConvertFrom-Json
$failures = [System.Collections.Generic.List[string]]::new()
$allowed = @('documented-source', 'historical-copy', 'candidate-evidence', 'release-separate')

if ($manifest.schema -ne 1) { $failures.Add("unsupported schema: $($manifest.schema)") }
foreach ($module in $manifest.modules) {
    $documented = Join-Path $Workspace ([string]$module.documentedSource -replace '/', '\')
    if (-not (Test-Path -LiteralPath $documented -PathType Leaf)) { $failures.Add("missing documented source: $($module.id)") }
    foreach ($group in $module.groups) {
        if ($allowed -notcontains [string]$group.status) { $failures.Add("unknown status $($group.status): $($module.id)/$($group.id)") }
        foreach ($relative in @($group.files) + @($group.callers) + @($group.evidence)) {
            $absolute = Join-Path $Workspace ([string]$relative -replace '/', '\')
            if (-not (Test-Path -LiteralPath $absolute -PathType Leaf)) { $failures.Add("missing $($module.id)/$($group.id): $relative") }
        }
        if ($group.status -eq 'release-separate' -and @($group.callers).Count -eq 0) {
            $failures.Add("release-separate group has no documented caller: $($module.id)/$($group.id)")
        }
    }
}

$usbCurrent = Join-Path $Workspace 'data\share\src\elishusb\elishusb.c'
$usbCopy = Join-Path $Workspace 'data\share\src\elishusb\elishusb.c.pre-ms'
$usbXe = Join-Path $Workspace 'data\xe\elish-windows\drivers\elishusb\elishusb.c'
$usbFix = Join-Path $Workspace 'work\dev\fixes\elishusb\elishusb.c'
$otg = Join-Path $Workspace 'release\usb\elishotg.c'
$linkCurrent = Join-Path $Workspace 'data\share\src\elishlink\elishlink.c'
$linkCopy = Join-Path $Workspace 'data\share\src\elishlink\elishlink.c.pre-hiber'
$linkXe = Join-Path $Workspace 'data\xe\elish-windows\drivers\elishlink\elishlink.c'
$linkFix = Join-Path $Workspace 'work\dev\fixes\elishlink\elishlink.c'

foreach ($p in @($usbCurrent, $usbCopy, $usbXe, $usbFix, $otg, $linkCurrent, $linkCopy, $linkXe, $linkFix)) {
    if (-not (Test-Path -LiteralPath $p -PathType Leaf)) { $failures.Add("missing hash input: $p") }
}
if ($failures.Count -eq 0) {
    $usbCurrentHash = (Get-FileHash -Algorithm SHA256 -LiteralPath $usbCurrent).Hash
    $usbCopyHash = (Get-FileHash -Algorithm SHA256 -LiteralPath $usbCopy).Hash
    $usbXeHash = (Get-FileHash -Algorithm SHA256 -LiteralPath $usbXe).Hash
    $usbFixHash = (Get-FileHash -Algorithm SHA256 -LiteralPath $usbFix).Hash
    $otgHash = (Get-FileHash -Algorithm SHA256 -LiteralPath $otg).Hash
    if ($usbCopyHash -ne $usbXeHash) { $failures.Add('elishusb historical copy mismatch') }
    if ($usbCurrentHash -eq $usbCopyHash -or $usbCurrentHash -eq $usbFixHash) { $failures.Add('elishusb source separation not proven') }
    if ($usbCurrentHash -eq $otgHash) { $failures.Add('elishotg unexpectedly equals elishusb') }

    $linkCurrentHash = (Get-FileHash -Algorithm SHA256 -LiteralPath $linkCurrent).Hash
    $linkCopyHash = (Get-FileHash -Algorithm SHA256 -LiteralPath $linkCopy).Hash
    $linkXeHash = (Get-FileHash -Algorithm SHA256 -LiteralPath $linkXe).Hash
    $linkFixHash = (Get-FileHash -Algorithm SHA256 -LiteralPath $linkFix).Hash
    if ($linkCopyHash -ne $linkXeHash) { $failures.Add('elishlink historical copy mismatch') }
    if ($linkCurrentHash -eq $linkCopyHash -or $linkCurrentHash -eq $linkFixHash -or $linkCopyHash -eq $linkFixHash) { $failures.Add('elishlink source separation not proven') }
}

if ($failures.Count) {
    Write-Output 'Result=FAIL'
    $failures | ForEach-Object { Write-Output "Failure=$_" }
    exit 2
}
Write-Output 'Result=PASS'
Write-Output ('Modules=' + @($manifest.modules).Count)
Write-Output ('Groups=' + (($manifest.modules | ForEach-Object { @($_.groups).Count } | Measure-Object -Sum).Sum))
Write-Output 'ElishusbCopyAndSeparation=PASS'
Write-Output 'ElishlinkCopyAndSeparation=PASS'
Write-Output 'ElishotgSeparate=PASS'
