#Requires -Version 7.0
$ErrorActionPreference = 'Stop'
$iso = Join-Path $PSScriptRoot 'Windows11-LTSC-2024-x64.iso'
$prefixBytes = 512MB
$total = 5112850432L
$chunkSize = 8MB
$parts = Join-Path $PSScriptRoot 'iso-ranges-8m'
$cdn = 'https://software-static.download.prss.microsoft.com/dbazure/888969d5-f34g-4e03-ac9d-1f9786c66749/26100.1742.240906-0331.ge_release_svc_refresh_CLIENT_LTSC_EVAL_x64FRE_en-us.iso'
New-Item -Path $parts -ItemType Directory -Force | Out-Null
$ranges = for ($first = [long]$prefixBytes; $first -lt $total; $first += $chunkSize) {
    [pscustomobject]@{ First = $first; Last = [Math]::Min($first + $chunkSize, $total) - 1 }
}

$rangeResults = @()
for ($pass = 1; $pass -le 5 -and @($rangeResults).Count -ne @($ranges).Count; $pass++) {
    Write-Output "Range pass $pass"
    $rangeResults = $ranges | ForEach-Object -Parallel {
    $r = $_
    $part = Join-Path $using:parts "$($r.First).part"
    if ((Get-Item -LiteralPath $part -ErrorAction SilentlyContinue).Length -eq ($r.Last - $r.First + 1)) {
        return $r.First
    }
    $span = "$($r.First)-$($r.Last)"
    $url = $using:cdn + '?elish-range=' + $span
    $expected = 'Content-Range: bytes ' + $span + '/' + $using:total
    try {
        $actual = & curl.exe --noproxy '*' --silent --show-error --fail --location --retry 2 --retry-all-errors --connect-timeout 15 --max-time 40 --range $span --dump-header - --output $part $url 2>&1
        if ($LASTEXITCODE -eq 0 -and $expected -in $actual -and
            (Get-Item -LiteralPath $part -ErrorAction SilentlyContinue).Length -eq ($r.Last - $r.First + 1)) {
            $r.First
        } else {
            Write-Warning "Range $span will be retried on the next pass."
        }
    } catch {
        Write-Warning "Range $span failed and will be retried."
    }
    } -ThrottleLimit 16
    Write-Output "Complete ranges: $(@($rangeResults).Count)/$(@($ranges).Count)"
}
if (@($rangeResults).Count -ne @($ranges).Count) { throw 'Range download incomplete.' }
if ((Get-Item -LiteralPath $iso).Length -eq $total) { return }
if ((Get-Item -LiteralPath $iso).Length -lt $prefixBytes) { throw 'Download prefix not ready.' }

$assembled = Join-Path $PSScriptRoot 'Windows11-LTSC-2024-x64.assembled'
$out = [IO.File]::Open($assembled, [IO.FileMode]::CreateNew, [IO.FileAccess]::Write)
try {
    $in = [IO.File]::Open($iso, [IO.FileMode]::Open, [IO.FileAccess]::Read, [IO.FileShare]::ReadWrite)
    try {
        $buffer = [byte[]]::new(1MB)
        $left = $prefixBytes
        while ($left -gt 0) {
            $count = $in.Read($buffer, 0, [Math]::Min($buffer.Length, $left))
            if ($count -eq 0) { throw 'Truncated prefix.' }
            $out.Write($buffer, 0, $count)
            $left -= $count
        }
    } finally { $in.Dispose() }
    foreach ($r in $ranges) {
        $part = Join-Path $parts "$($r.First).part"
        $in = [IO.File]::OpenRead($part)
        try { $in.CopyTo($out) } finally { $in.Dispose() }
    }
} finally { $out.Dispose() }
if ((Get-Item -LiteralPath $assembled).Length -ne $total) { throw 'Assembled ISO length mismatch.' }
$hash = Get-FileHash -LiteralPath $assembled -Algorithm SHA256
$hash | Format-List
if ($hash.Hash -ne '67CEC5865EAA037A72DDC633A717A10A2BED50778862267223DDB9C60EF5DA68') {
    throw 'Assembled ISO hash differs from the published LTSC Evaluation hash.'
}
$prefixBackup = Join-Path $PSScriptRoot 'Windows11-LTSC-2024-x64.prefix'
if (Test-Path -LiteralPath $prefixBackup) { throw 'Existing ISO prefix backup.' }
Move-Item -LiteralPath $iso -Destination $prefixBackup
Move-Item -LiteralPath $assembled -Destination $iso
Write-Output 'ISO_VERIFIED_AND_READY'
