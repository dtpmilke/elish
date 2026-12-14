param(
    [string]$Root = 'C:\elish-pc\work\iso-parts32',
    [string]$Output = 'C:\elish-pc\work\Windows11_Client_arm64_ru-ru_26300_9457.iso',
    [long]$TotalBytes = 8487176192,
    [long]$PartBytes = 33554432
)

$count = [int][math]::Ceiling($TotalBytes / $PartBytes)
$parts = for ($i = 0; $i -lt $count; $i++) {
    $path = Join-Path $Root ('part-{0:D3}.bin' -f $i)
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
        throw "Missing part ${i}: $path"
    }
    $expected = [math]::Min($PartBytes, $TotalBytes - ($i * $PartBytes))
    $length = (Get-Item -LiteralPath $path).Length
    if ($length -ne $expected) {
        throw "Wrong length for part ${i}: got $length, expected $expected"
    }
    Get-Item -LiteralPath $path
}

$partial = "$Output.partial"
if (Test-Path -LiteralPath $partial) { Remove-Item -LiteralPath $partial -Force }
$out = [System.IO.File]::Open($partial, [System.IO.FileMode]::CreateNew, [System.IO.FileAccess]::Write, [System.IO.FileShare]::None)
try {
    foreach ($part in $parts) {
        $in = [System.IO.File]::OpenRead($part.FullName)
        try { $in.CopyTo($out) } finally { $in.Dispose() }
    }
} finally { $out.Dispose() }

if ((Get-Item -LiteralPath $partial).Length -ne $TotalBytes) {
    throw 'Assembled ISO length mismatch'
}
Move-Item -LiteralPath $partial -Destination $Output -Force
Get-FileHash -LiteralPath $Output -Algorithm SHA256
