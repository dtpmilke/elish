[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$TaskRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$Workspace = (Resolve-Path (Join-Path $TaskRoot '..\..\..')).Path
$releaseRoot = Join-Path $Workspace 'release'
$auditPath = Join-Path $TaskRoot 'RELEASE-CONSUMER-AUDIT.md'
$broken = [System.Collections.Generic.List[string]]::new()
$checked = 0

foreach ($file in Get-ChildItem -LiteralPath $releaseRoot -Recurse -File -Filter '*.md') {
    $text = Get-Content -LiteralPath $file.FullName -Raw
    foreach ($match in [regex]::Matches($text, '\[[^\]]+\]\(([^)]+)\)')) {
        $raw = [string]$match.Groups[1].Value
        if ($raw -match '^(https?://|mailto:|#)') { continue }
        $relative = ($raw -split '[#?]')[0]
        if ([string]::IsNullOrWhiteSpace($relative)) { continue }
        $checked++
        $target = Join-Path $file.DirectoryName $relative
        if (-not (Test-Path -LiteralPath $target)) {
            $broken.Add(($file.FullName.Substring($releaseRoot.Length + 1) + ': ' + $raw))
        }
    }
}
if (-not (Test-Path -LiteralPath $auditPath -PathType Leaf)) { $broken.Add('missing RELEASE-CONSUMER-AUDIT.md') }

if ($broken.Count) {
    Write-Output 'Result=FAIL'
    $broken | ForEach-Object { Write-Output "Failure=$_" }
    exit 2
}
Write-Output 'Result=PASS'
Write-Output ('CheckedLinks=' + $checked)
Write-Output 'BrokenLinks=0'
Write-Output 'Scope=local-Markdown-links-only'
