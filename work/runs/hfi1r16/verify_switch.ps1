# Exercise the packaged switch with real signed files in a disposable local directory.
$ErrorActionPreference = 'Stop'
$package = Join-Path $PSScriptRoot 'package/hfi1r16'
$pins = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'package/manifest.json') -Raw | ConvertFrom-Json
$fixture = [IO.Path]::Combine([IO.Path]::GetTempPath(),'elish-r16-switch-' + [guid]::NewGuid().ToString('N'))
$null = [IO.Directory]::CreateDirectory($fixture)
$original = Join-Path $package 'qcdxkm8250.r9.sys'
$candidate = Join-Path $package 'qcdxkm8250.signed.sys'
$target = Join-Path $fixture 'qcdxkm8250.sys'
$scriptPath = Join-Path $package 'switch.ps1'
$realStore = "C:\Windows\System32\DriverStore\FileRepository\qcdx8250.inf_arm64_a5505ccbf9897acf"
$template = [IO.File]::ReadAllText($scriptPath)
try {
    if ((Get-FileHash -LiteralPath $scriptPath).Hash -ne $pins.files.'switch.ps1' -or
        [regex]::Matches($template,[regex]::Escape($realStore)).Count -ne 1) { throw 'Unexpected packaged switch' }
    $body = [scriptblock]::Create($template.Replace($realStore,$fixture.Replace("'","''")))
    function Get-CimInstance { [pscustomobject]@{State='Stopped'} }
    function Get-ItemProperty { [pscustomobject]@{Start=4} }
    function Test-Path([string]$LiteralPath) {
        if ($LiteralPath -in @('HKLM:\SYSTEM\CurrentControlSet\Services\QCDX\StartOverride','C:\elish\gpu\armed')) { return $false }
        return [IO.File]::Exists($LiteralPath)
    }
    function Write-VolumeCache([string]$DriveLetter) {
        if ($DriveLetter -ne 'C') { throw 'Unexpected flush target' }
    }
    [IO.File]::Copy($original,$target)
    $switched = & $body -Mode Apply -Source $candidate
    if ((Get-FileHash -LiteralPath $target).Hash -ne $pins.signed_sha256 -or $switched -notlike 'SWITCH_OK Mode=Apply *') {
        throw 'Local switch to r16 failed'
    }
    $restored = & $body -Mode Rollback -Source $original
    if ((Get-FileHash -LiteralPath $target).Hash -ne $pins.rollback_sha256 -or $restored -notlike 'SWITCH_OK Mode=Rollback *') {
        throw 'Local r9 rollback failed'
    }
    $backups = @([IO.Directory]::GetFiles($fixture,'qcdxkm8250-hfi1r16-*.sys') | ForEach-Object {
        (Get-FileHash -LiteralPath $_).Hash.ToLowerInvariant()
    })
    if ($backups.Count -ne 2 -or $pins.rollback_sha256 -notin $backups -or $pins.signed_sha256 -notin $backups) {
        throw 'Atomic replacement backups incorrect'
    }
    [ordered]@{scope='isolated host directory; service, registry and volume flush simulated'
               switch_sha256=$pins.files.'switch.ps1'; apply_sha256=$pins.signed_sha256
               restored_sha256=$pins.rollback_sha256; authenticode='Valid'; backup_count=$backups.Count} | ConvertTo-Json
} finally {
    foreach ($file in [IO.Directory]::GetFiles($fixture)) { [IO.File]::Delete($file) }
    [IO.Directory]::Delete($fixture)
}
