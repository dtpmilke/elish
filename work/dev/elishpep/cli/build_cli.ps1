# Native offline ARM64 build of elishpep-cli.exe (pure Win32, zero-CRT, KERNEL32.dll only).
param(
    [string]$OutDir = (Join-Path (Split-Path -Parent $PSScriptRoot) 'out')
)

$ErrorActionPreference = 'Stop'
$cliDir = $PSScriptRoot
$root   = Split-Path -Parent $cliDir
$V      = '10.0.28000.0'

function Find-Winsdk {
    $candidates = @(
        (Join-Path $root 'winsdk'),
        'C:\elish-pc\work\dev\elishpep-lab\winsdk',
        'C:\elish-pc\work\dev\elishpcie-gpio20\winsdk'
    )
    foreach ($c in $candidates) {
        if (Test-Path (Join-Path $c 'microsoft.windows.sdk.cpp.10.0.28000.2957\c')) { return $c }
    }
    return $null
}

$wroot = Find-Winsdk
if (-not $wroot) { throw 'Windows SDK tree not found in expected winsdk locations.' }
$sdk = Join-Path $wroot 'microsoft.windows.sdk.cpp.10.0.28000.2957\c'

function Find-LlvmTool([string]$name) {
    $cmd = Get-Command $name -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }
    $fallback = Join-Path 'C:\Program Files\LLVM\bin' $name
    if (Test-Path $fallback) { return $fallback }
    throw "$name not found"
}

$clang   = Find-LlvmTool 'clang.exe'
$lld     = Find-LlvmTool 'lld-link.exe'
$readobj = Find-LlvmTool 'llvm-readobj.exe'

foreach ($d in @("$sdk\Include\$V\um", "$sdk\Include\$V\shared", "$sdk\Include\$V\ucrt")) {
    if (-not (Test-Path $d)) { throw "SDK include dir not found: $d" }
}

New-Item -ItemType Directory -Force $OutDir | Out-Null

$srcFile = Join-Path $cliDir 'elishpep_cli.c'
$objFile = Join-Path $OutDir 'elishpep_cli.obj'
$exeFile = Join-Path $OutDir 'elishpep-cli.exe'

# Use the official Windows SDK ARM64 kernel32.Lib (extracted tree or single-file extract from nupkg).
$k32Candidates = @(
    (Join-Path $wroot 'microsoft.windows.sdk.cpp.arm64.10.0.28000.2957\c\um\arm64\kernel32.Lib'),
    (Join-Path $wroot "microsoft.windows.sdk.cpp.arm64.10.0.28000.2957\c\Lib\$V\um\arm64\kernel32.lib")
)
$k32Lib = $k32Candidates | Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $k32Lib) {
    $nupkg = 'C:\elish-pc\data\share\winsdk\microsoft.windows.sdk.cpp.arm64.10.0.28000.2957.nupkg'
    if (-not (Test-Path $nupkg)) { throw "ARM64 SDK kernel32.Lib not found and $nupkg missing." }
    $k32Lib = Join-Path $OutDir 'kernel32.arm64.lib'
    if (-not (Test-Path $k32Lib)) {
        Add-Type -AssemblyName System.IO.Compression.FileSystem
        $zip = [IO.Compression.ZipFile]::OpenRead($nupkg)
        try {
            $entry = $zip.GetEntry('c/um/arm64/kernel32.Lib')
            if (-not $entry) { throw "c/um/arm64/kernel32.Lib not found in $nupkg" }
            [IO.Compression.ZipFileExtensions]::ExtractToFile($entry, $k32Lib, $true)
        } finally {
            $zip.Dispose()
        }
    }
}

$cflags = @(
    '--driver-mode=cl',
    '--target=aarch64-pc-windows-msvc',
    '/c', '/GS-', '/O2', '/Zl', '/W4', '/Gy', '/Gs65536',
    '-fno-builtin',
    '-Wno-ignored-pragma-intrinsic',
    '-Wno-microsoft-anon-tag',
    '-Wno-pragma-pack',
    '-Wno-unknown-pragmas',
    '-Wno-ignored-attributes',
    '-D_ARM64_', '-D_ARM64', '-DARM64', '-D_WIN64',
    '-D_WIN32_WINNT=0x0A00', '-DWINVER=0x0A00', '-DUNICODE', '-D_UNICODE',
    "/imsvc$sdk\Include\$V\um",
    "/imsvc$sdk\Include\$V\shared",
    "/imsvc$sdk\Include\$V\ucrt",
    "/Fo$objFile",
    $srcFile
)

Write-Output "Compiling $srcFile..."
& $clang @cflags
if ($LASTEXITCODE -ne 0) { throw "clang failed ($LASTEXITCODE)" }

$lflags = @(
    '/SUBSYSTEM:CONSOLE,6.02',
    '/ENTRY:mainCRTStartup',
    '/MACHINE:ARM64',
    '/NODEFAULTLIB',
    '/DYNAMICBASE',
    '/HIGHENTROPYVA',
    '/NXCOMPAT',
    '/TSAWARE',
    '/OPT:REF',
    '/INCREMENTAL:NO',
    '/RELEASE',
    "/OUT:$exeFile",
    $objFile,
    $k32Lib
)

Write-Output "Linking $exeFile (lib: $k32Lib)..."
& $lld @lflags
if ($LASTEXITCODE -ne 0) { throw "lld-link failed ($LASTEXITCODE)" }

$info = Get-Item $exeFile
$sha1 = (Get-FileHash $exeFile -Algorithm SHA1).Hash
Write-Output ""
Write-Output ("EXE:  {0} ({1} bytes)" -f $exeFile, $info.Length)
Write-Output ("SHA1: {0}" -f $sha1)
Write-Output ""
Write-Output "=== llvm-readobj --file-headers --sections --coff-imports ==="
& $readobj --file-headers --sections --coff-imports $exeFile
if ($LASTEXITCODE -ne 0) { throw "llvm-readobj failed ($LASTEXITCODE)" }
