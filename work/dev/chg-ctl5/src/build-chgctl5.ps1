# chg-ctl5: native Windows build fallback.
# WSL in this session is blocked by Wsl/E_ACCESSDENIED, so the same clang/lld flags
# as build-chgctl5.sh are used with the Windows LLVM installation and the WDK/SDK
# nupkgs from C:\elish-pc\data\share\winsdk. The canonical WSL script remains
# build-chgctl5.sh; this script only changes how the toolchain is located.
#
# Usage: powershell -NoProfile -ExecutionPolicy Bypass -File .\build-chgctl5.ps1
$ErrorActionPreference = 'Stop'

$Root = Split-Path -Parent $PSScriptRoot
$Src  = Join-Path $Root 'src'
$Out  = Join-Path $Root 'out'
$Tool = Join-Path $Root '.toolchain'
$W    = Join-Path $Tool 'wdk\c'
$S    = Join-Path $Tool 'sdk\c'
$V    = '10.0.28000.0'
$Log  = Join-Path $Out 'build.log'
$Sys  = Join-Path $Out 'elishbat-chgctl5.unsigned.sys'
$Map  = Join-Path $Out 'elishbat-chgctl5.map'
$Obj  = Join-Path $Out 'elishbat.obj'

$Clang = 'C:\Program Files\LLVM\bin\clang.exe'
$Lld   = 'C:\Program Files\LLVM\bin\lld-link.exe'
if (-not (Test-Path -LiteralPath $Clang)) { $Clang = (Get-Command clang.exe).Source }
if (-not (Test-Path -LiteralPath $Lld))   { $Lld   = (Get-Command lld-link.exe).Source }

New-Item -ItemType Directory -Force -Path $Out | Out-Null

function Extract-Prefix([string]$Nupkg, [string]$Dest, [string[]]$Prefixes) {
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    New-Item -ItemType Directory -Force -Path $Dest | Out-Null
    $z = [IO.Compression.ZipFile]::OpenRead($Nupkg)
    try {
        foreach ($e in $z.Entries) {
            if ($e.FullName.EndsWith('/')) { continue }
            $match = $false
            foreach ($p in $Prefixes) {
                if ($e.FullName.StartsWith($p)) { $match = $true; break }
            }
            if (-not $match) { continue }
            $target = Join-Path $Dest ($e.FullName -replace '/', '\')
            $dir = Split-Path -Parent $target
            if (-not (Test-Path -LiteralPath $dir)) { New-Item -ItemType Directory -Force -Path $dir | Out-Null }
            [IO.Compression.ZipFileExtensions]::ExtractToFile($e, $target, $false)
        }
    } finally { $z.Dispose() }
}

# The WDK/SDK nupkgs are read-only inputs outside this task directory; only the
# selected headers/libs are copied into .toolchain (inside the task directory).
if (-not (Test-Path -LiteralPath (Join-Path $W "Lib\$V\km\ARM64\ntoskrnl.lib"))) {
    Extract-Prefix 'C:\elish-pc\data\share\winsdk\microsoft.windows.wdk.arm64.10.0.28000.2526.nupkg' (Join-Path $Tool 'wdk') @(
        'c/Include/10.0.28000.0/km/',
        'c/Include/10.0.28000.0/shared/',
        'c/Lib/10.0.28000.0/km/ARM64/'
    )
}
if (-not (Test-Path -LiteralPath (Join-Path $S "Include\$V\shared"))) {
    Extract-Prefix 'C:\elish-pc\data\share\winsdk\microsoft.windows.sdk.cpp.10.0.28000.2957.nupkg' (Join-Path $Tool 'sdk') @(
        'c/Include/10.0.28000.0/shared/'
    )
}

function Invoke-Logged([string]$Exe, [string[]]$ArgList, [string]$LogPath) {
    Add-Content -LiteralPath $LogPath -Value ("+ " + $Exe + " " + ($ArgList -join ' '))
    # Native stderr must not become a terminating error under ErrorActionPreference=Stop.
    $old = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    try {
        $output = & $Exe @ArgList 2>&1
        $rc = $LASTEXITCODE
    } finally {
        $ErrorActionPreference = $old
    }
    $output | ForEach-Object { $_.ToString() } | Add-Content -LiteralPath $LogPath
    return $rc
}

Set-Content -LiteralPath $Log -Value '' -Encoding UTF8
Add-Content -LiteralPath $Log -Value ("# " + ((& $Clang --version | Select-Object -First 1)))
Add-Content -LiteralPath $Log -Value ("# " + ((& $Lld --version | Select-Object -First 1)))
$compile = @(
    '--driver-mode=cl', '--target=aarch64-pc-windows-msvc',
    '/c', '/kernel', '/GS-', '/O2', '/Zl', '/W3', '/Gy',
    '-Wno-ignored-pragma-intrinsic', '-Wno-microsoft-anon-tag',
    '-Wno-pragma-pack', '-Wno-unknown-pragmas',
    '-D_ARM64_', '-D_ARM64', '-DARM64', '-D_WIN64', '-DWINNT=1',
    '-D_WIN32_WINNT=0x0A00', '-DNTDDI_VERSION=0x0A000010',
    '-DPOOL_NX_OPTIN=1', '-D_KERNEL_MODE',
    "/I$W\Include\$V\km\crt", "/I$W\Include\$V\km",
    "/I$W\Include\$V\shared", "/I$S\Include\$V\shared",
    "/Fo$Out\", 'elishbat.c'
)
Push-Location $Src
try { $rc = Invoke-Logged $Clang $compile $Log } finally { Pop-Location }
if ($rc -ne 0) {
    Add-Content -LiteralPath $Log -Value "BUILD FAILED rc=$rc"
    Get-Content -LiteralPath $Log | Select-Object -Last 60
    exit $rc
}

$link = @(
    '/DRIVER', '/SUBSYSTEM:NATIVE,10.0', '/TSAWARE:NO', '/ENTRY:DriverEntry',
    '/MACHINE:ARM64', '/NODEFAULTLIB', '/RELEASE', '/OPT:REF',
    "/MAP:$Map", "/OUT:$Sys", $Obj,
    "$W\Lib\$V\km\ARM64\ntoskrnl.lib",
    "$W\Lib\$V\km\ARM64\hal.lib",
    "$W\Lib\$V\km\ARM64\battc.lib"
)
$rc = Invoke-Logged $Lld $link $Log
if ($rc -ne 0) {
    Add-Content -LiteralPath $Log -Value "BUILD FAILED rc=$rc"
    Get-Content -LiteralPath $Log | Select-Object -Last 60
    exit $rc
}

Add-Content -LiteralPath $Log -Value ("BUILD OK: " + $Sys)
$sysHash = (Get-FileHash -LiteralPath $Sys -Algorithm SHA1).Hash.ToLower()
$srcHash = (Get-FileHash -LiteralPath (Join-Path $Src 'elishbat.c') -Algorithm SHA1).Hash.ToLower()
Add-Content -LiteralPath $Log -Value ("sha1 sys: " + $sysHash)
Add-Content -LiteralPath $Log -Value ("sha1 src: " + $srcHash)
$sha = "$sysHash  ../out/elishbat-chgctl5.unsigned.sys`n$srcHash  elishbat.c`n"
[IO.File]::WriteAllText((Join-Path $Out 'sha1'), $sha, [Text.Encoding]::ASCII)

Get-Content -LiteralPath $Log
Write-Host ("sha1 sys: {0}" -f $sysHash)
Write-Host ("sha1 src: {0}" -f $srcHash)
Get-Item -LiteralPath $Sys, $Map, $Obj, $Log, (Join-Path $Out 'sha1') |
    Select-Object FullName, Length | Format-Table -AutoSize
