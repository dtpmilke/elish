[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][ValidateSet('Apply', 'Rollback')][string]$Mode,
    [Parameter(Mandatory = $true)][string]$Source
)
$ErrorActionPreference = 'Stop'
$p1x = '1E2BEA090AA2BFAA3925CDAAE9D50B048A19B931'
$fwt3 = 'F928E9904AA48FDECD2010069BFD94B99619A8F9'
$expected = if ($Mode -eq 'Apply') { $p1x } else { $fwt3 }
$desired = if ($Mode -eq 'Apply') { $fwt3 } else { $p1x }
$root = 'HKLM:\SYSTEM\CurrentControlSet\Services\QCDX'
$store = 'C:\Windows\System32\DriverStore\FileRepository\qcdx8250.inf_arm64_a5505ccbf9897acf'
$target = Join-Path $store 'qcdxkm8250.sys'

function Assert-Driver([string]$Path, [string]$Hash) {
    if ((Get-FileHash -LiteralPath $Path -Algorithm SHA1).Hash -ne $Hash) { throw "SHA1 mismatch: $Path" }
    if ((Get-AuthenticodeSignature -LiteralPath $Path).Status -ne 'Valid') {
        throw "Authenticode invalid: $Path"
    }
}
function Assert-Quiescent {
    $service = Get-CimInstance Win32_SystemDriver -Filter "Name='QCDX'"
    if (-not $service -or $service.State -ne 'Stopped' -or
        (Get-ItemProperty -LiteralPath $root).Start -ne 4 -or
        (Test-Path -LiteralPath "$root\StartOverride") -or
        (Test-Path -LiteralPath 'C:\elish\gpu\armed')) { throw 'QCDX is not quiescent' }
}

Assert-Quiescent
Assert-Driver $Source $desired
Assert-Driver $target $expected
$stamp = [Guid]::NewGuid().ToString('N')
$stage = Join-Path $store "qcdxkm8250-fwt4-journal-stage-$stamp.sys"
$saved = Join-Path $store "qcdxkm8250-fwt4-journal-$stamp.sys"
try {
    Copy-Item -LiteralPath $Source -Destination $stage
    Assert-Driver $stage $desired
    Assert-Quiescent
    Assert-Driver $target $expected
    [IO.File]::Replace($stage, $target, $saved)
    try {
        Assert-Driver $target $desired
        Assert-Driver $saved $expected
        Assert-Quiescent
        Write-VolumeCache -DriveLetter C | Out-Null
    } catch {
        Assert-Driver $saved $expected
        [IO.File]::Replace($saved, $target, [NullString]::Value)
        Assert-Driver $target $expected
        Write-VolumeCache -DriveLetter C | Out-Null
        throw
    }
    "SWITCH_OK Mode=$Mode SHA1=$desired Valid START=4 FLUSH=ok BACKUP=$saved"
} finally {
    if (Test-Path -LiteralPath $stage) { Remove-Item -LiteralPath $stage -Force }
}
