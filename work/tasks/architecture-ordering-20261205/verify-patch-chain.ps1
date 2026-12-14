[CmdletBinding()]
param()

$ErrorActionPreference = 'Stop'
$TaskRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$Workspace = (Resolve-Path (Join-Path $TaskRoot '..\..\..')).Path
$failures = [System.Collections.Generic.List[string]]::new()

function Check-Path([string]$relative) {
    if (-not (Test-Path -LiteralPath (Join-Path $Workspace $relative) -PathType Leaf)) {
        $failures.Add("missing file: $relative")
    }
}

$canonical = 'work\dev\p2e\qcdxkm8250-s4a-p2e.unsigned.sys'
$historical = 'work\releases\gpu-p2e-stable\qcdxkm8250-s4a-p2e.unsigned.sys'
Check-Path $canonical
Check-Path $historical
if ((Test-Path (Join-Path $Workspace $canonical)) -and (Test-Path (Join-Path $Workspace $historical))) {
    $a = (Get-FileHash -Algorithm SHA256 (Join-Path $Workspace $canonical)).Hash
    $b = (Get-FileHash -Algorithm SHA256 (Join-Path $Workspace $historical)).Hash
    if ($a -ne $b) { $failures.Add("canonical/history p2e hash mismatch: $a != $b") }
}

$edges = @(
    @{ File = 'work\dev\p2a\build_p2a.py'; Pattern = 'work/dev/p1z/qcdxkm8250-s4a-p1z.unsigned.sys'; Output = 'work\dev\p2a\qcdxkm8250-s4a-p2a.unsigned.sys' },
    @{ File = 'work\dev\p2b\build_p2b.py'; Pattern = 'work/dev/p2a/qcdxkm8250-s4a-p2a.unsigned.sys'; Output = 'work\dev\p2b\qcdxkm8250-s4a-p2b.unsigned.sys' },
    @{ File = 'work\dev\p2c\build_p2c.py'; Pattern = 'work/dev/p2b/qcdxkm8250-s4a-p2b.unsigned.sys'; Output = 'work\dev\p2c\qcdxkm8250-s4a-p2c.unsigned.sys' },
    @{ File = 'work\dev\p2d\build_p2d.py'; Pattern = 'work/dev/p2c/qcdxkm8250-s4a-p2c.unsigned.sys'; Output = 'work\dev\p2d\qcdxkm8250-s4a-p2d.unsigned.sys' },
    @{ File = 'work\dev\p2e\build_p2e.py'; Pattern = 'work/dev/p2d/qcdxkm8250-s4a-p2d.unsigned.sys'; Output = 'work\dev\p2e\qcdxkm8250-s4a-p2e.unsigned.sys' },
    @{ File = 'work\dev\p2k\build_p2k_renderkm.py'; Pattern = 'p2j'; Output = 'work\dev\p2k\qcdxkm8250-s4a-p2k-renderkm.unsigned.sys' }
)

foreach ($edge in $edges) {
    Check-Path $edge.File
    Check-Path $edge.Output
    $file = Join-Path $Workspace $edge.File
    if (Test-Path -LiteralPath $file -PathType Leaf) {
        $text = Get-Content -LiteralPath $file -Raw
        if ($text -notmatch [regex]::Escape($edge.Pattern)) {
            $failures.Add("edge missing: $($edge.File) does not name $($edge.Pattern)")
        }
    }
}

foreach ($name in @('p2f','p2g','p2h','p2i','p2j')) {
    $file = Join-Path $Workspace "work\dev\$name\build_$name.py"
    $output = Join-Path $Workspace "work\dev\$name\qcdxkm8250-s4a-$name.unsigned.sys"
    Check-Path "work\dev\$name\build_$name.py"
    Check-Path "work\dev\$name\qcdxkm8250-s4a-$name.unsigned.sys"
    if (Test-Path -LiteralPath $file -PathType Leaf) {
        $text = Get-Content -LiteralPath $file -Raw
        if ($text -match 'gpu-p2e-stable') { $failures.Add("opaque p2e source remains: $file") }
        if ($text -notmatch 'work[\\/]dev[\\/]p2e') { $failures.Add("canonical p2e source missing: $file") }
    }
}

$p1Signed = 'work\dev\signed\qcdxkm8250-s4a-p1c.sys'
Check-Path $p1Signed

$p1Names = 'd','e','f','g','h','i','j','k','l','m','n','o','p','q','r','s','t','u','v','w','x','y','z'
foreach ($name in $p1Names) {
    $scriptName = if ($name -in @('e','g')) { "apply-p1$name.ps1" } else { "build_p1$name.py" }
    Check-Path "work\dev\p1$name\$scriptName"
    Check-Path "work\dev\p1$name\qcdxkm8250-s4a-p1$name.unsigned.sys"
}

$p1Edges = @(
    @{ File = 'work\dev\p1d\build_p1d.py'; Patterns = @('work\dev\signed\qcdxkm8250-s4a-p1c.sys') },
    @{ File = 'work\dev\p1e\apply-p1e.ps1'; Patterns = @('previous = p1c') },
    @{ File = 'work\dev\p1f\build_p1f.py'; Patterns = @('work\dev\signed\qcdxkm8250-s4a-p1c.sys') },
    @{ File = 'work\dev\p1g\apply-p1g.ps1'; Patterns = @('previous = p1c') },
    @{ File = 'work\dev\p1h\build_p1h.py'; Patterns = @('p1g/qcdxkm8250-s4a-p1g.unsigned.sys', 'p1e/qcdxkm8250-s4a-p1e.unsigned.sys') },
    @{ File = 'work\dev\p1i\build_p1i.py'; Patterns = @('p1h/qcdxkm8250-s4a-p1h.unsigned.sys') },
    @{ File = 'work\dev\p1j\build_p1j.py'; Patterns = @('p1i/qcdxkm8250-s4a-p1i.unsigned.sys') },
    @{ File = 'work\dev\p1k\build_p1k.py'; Patterns = @('p1j/qcdxkm8250-s4a-p1j.unsigned.sys') },
    @{ File = 'work\dev\p1l\build_p1l.py'; Patterns = @('p1k/qcdxkm8250-s4a-p1k.unsigned.sys') },
    @{ File = 'work\dev\p1m\build_p1m.py'; Patterns = @('p1l') },
    @{ File = 'work\dev\p1n\build_p1n.py'; Patterns = @('p1m') },
    @{ File = 'work\dev\p1o\build_p1o.py'; Patterns = @("'p1n/qcdxkm8250-s4a-p1n.unsigned.sys'", "'p1m/qcdxkm8250-s4a-p1m.unsigned.sys'") },
    @{ File = 'work\dev\p1p\build_p1p.py'; Patterns = @('p1n') },
    @{ File = 'work\dev\p1q\build_p1q.py'; Patterns = @('p1n') },
    @{ File = 'work\dev\p1r\build_p1r.py'; Patterns = @('p1q') },
    @{ File = 'work\dev\p1s\build_p1s.py'; Patterns = @('p1r') },
    @{ File = 'work\dev\p1t\build_p1t.py'; Patterns = @('p1r') },
    @{ File = 'work\dev\p1u\build_p1u.py'; Patterns = @('p1r') },
    @{ File = 'work\dev\p1v\build_p1v.py'; Patterns = @('p1r', 'p1o') },
    @{ File = 'work\dev\p1w\build_p1w.py'; Patterns = @('/p1r/qcdxkm8250-s4a-p1r.unsigned.sys', '/p1t/qcdxkm8250-s4a-p1t.unsigned.sys', '/p1v/qcdxkm8250-s4a-p1v.unsigned.sys') },
    @{ File = 'work\dev\p1x\build_p1x.py'; Patterns = @("'p1w'", "'p1r'", "'p1v'") },
    @{ File = 'work\dev\p1y\build_p1y.py'; Patterns = @("'p1x'", 'qcdxkm8250-s4a-p1x.unsigned.sys') },
    @{ File = 'work\dev\p1z\build_p1z.py'; Patterns = @('work/dev/p1y/qcdxkm8250-s4a-p1y.unsigned.sys') }
)

foreach ($edge in $p1Edges) {
    $file = Join-Path $Workspace $edge.File
    if (-not (Test-Path -LiteralPath $file -PathType Leaf)) { continue }
    $text = Get-Content -LiteralPath $file -Raw
    foreach ($pattern in $edge.Patterns) {
        if ($text -notmatch [regex]::Escape($pattern)) {
            $failures.Add("p1 edge missing: $($edge.File) does not name $pattern")
        }
    }
}

$p1uRelative = 'work\dev\p1u\build_p1u.py'
$p1uFile = Join-Path $Workspace $p1uRelative
if (Test-Path -LiteralPath $p1uFile -PathType Leaf) {
    $p1uText = Get-Content -LiteralPath $p1uFile -Raw
    if ($p1uText -match 'chg-ctl5.*\.toolchain') { $failures.Add("stale toolchain caller remains: $p1uRelative -> chg-ctl5/.toolchain") }
    if ($p1uText -notmatch 'chg-ctl6.*\.toolchain') { $failures.Add("retained toolchain caller missing: $p1uRelative -> chg-ctl6/.toolchain") }
    if ($p1uText -notmatch 'assert hashlib\.sha1\(hraw\)\.hexdigest\(\) == HDR_SHA1') { $failures.Add("exact header SHA guard missing: $p1uRelative") }
}

$cacheManifestRelative = 'work\tasks\architecture-ordering-20261205\TOOLCHAIN-CACHE.json'
$cacheManifestFile = Join-Path $Workspace $cacheManifestRelative
Check-Path $cacheManifestRelative
if (Test-Path -LiteralPath $cacheManifestFile -PathType Leaf) {
    $cacheManifest = Get-Content -LiteralPath $cacheManifestFile -Raw | ConvertFrom-Json
    if ([string]$cacheManifest.retainedCanonicalCache -ne 'work/dev/chg-ctl6/.toolchain') { $failures.Add('retained toolchain manifest path is not chg-ctl6/.toolchain') }
    if ([string]$cacheManifest.migrationState -ne 'migrated-recoverable') { $failures.Add('toolchain migration state is not migrated-recoverable') }
    if ([string]$cacheManifest.buildExecutionState -ne 'not-executed') { $failures.Add('build execution state is not not-executed') }
    if ([string]$cacheManifest.deviceExecutionState -ne 'not-executed') { $failures.Add('device execution state is not not-executed') }
    if ($null -eq $cacheManifest.headerContract) { $failures.Add('toolchain header contract missing') }
    else {
        $headerRelative = [string]$cacheManifest.headerContract.relativePath
        $headerFile = Join-Path $Workspace (([string]$cacheManifest.retainedCanonicalCache + '/' + $headerRelative) -replace '/', '\')
        if (-not (Test-Path -LiteralPath $headerFile -PathType Leaf)) { $failures.Add("retained header missing: $headerFile") }
        else {
            $headerSha1 = (Get-FileHash -Algorithm SHA1 -LiteralPath $headerFile).Hash.ToLowerInvariant()
            if ($headerSha1 -ne ([string]$cacheManifest.headerContract.sha1).ToLowerInvariant()) { $failures.Add("retained header SHA1 mismatch: $headerSha1") }
        }
    }
}

foreach ($relative in @(
    'data\xe\elish-gpu\work\bin\qcdxkm8250.sys',
    'data\share\drv\linux-ref\xiaomi-elish-r-oss\drivers\gpu\msm\adreno_a6xx_gmu.c',
    'data\share\drv\linux-ref\v6.6\drivers\gpu\drm\msm\adreno\a6xx_gmu.c'
)) {
    Check-Path $relative
}

if ($failures.Count) {
    Write-Output 'Result=FAIL'
    $failures | ForEach-Object { Write-Output "Failure=$_" }
    exit 2
}
Write-Output 'Result=PASS'
Write-Output 'CanonicalP2E=work/dev/p2e/qcdxkm8250-s4a-p2e.unsigned.sys'
Write-Output 'CheckedEdges=35'
