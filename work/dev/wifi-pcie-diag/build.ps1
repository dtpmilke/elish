# Native Windows build of elishpcie (ARM64, WDM, non-PnP), clang-cl + lld-link.
# WDK/SDK are the nupkgs from C:\elish-pc\data\share\winsdk, extracted into .\winsdk.
# No signing here: output is *.unsigned.sys (the coordinator signs/deploys).
param(
    [string]$OutDir = (Join-Path $PSScriptRoot 'out'),
    [string]$Log    = (Join-Path $PSScriptRoot 'build.log')
)

$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$src  = Join-Path $root 'src'
$wroot = 'C:\elish-pc\work\dev\elishpcie-gpio20\winsdk'
$wdk = Join-Path $wroot 'microsoft.windows.wdk.arm64.10.0.28000.2526\c'
$sdk = Join-Path $wroot 'microsoft.windows.sdk.cpp.10.0.28000.2957\c'
$V   = '10.0.28000.0'

$clang = (Get-Command clang.exe -ErrorAction SilentlyContinue).Source
if (-not $clang -and (Test-Path 'C:\Program Files\LLVM\bin\clang.exe')) { $clang = 'C:\Program Files\LLVM\bin\clang.exe' }
$lld = (Get-Command lld-link.exe -ErrorAction SilentlyContinue).Source
if (-not $lld -and (Test-Path 'C:\Program Files\LLVM\bin\lld-link.exe')) { $lld = 'C:\Program Files\LLVM\bin\lld-link.exe' }
if (-not $clang -or -not $lld) { throw 'clang.exe / lld-link.exe not found' }

foreach ($d in @("$wdk\Include\$V\km", "$sdk\Include\$V\shared")) {
    if (-not (Test-Path $d)) { throw "not found: $d (extract the nupkgs into .\winsdk first)" }
}

New-Item -ItemType Directory -Force $OutDir | Out-Null
$obj = Join-Path $OutDir 'elishpcie.obj'
$sys = Join-Path $OutDir 'elishpcie-diag.unsigned.sys'
$map = Join-Path $OutDir 'elishpcie-diag.map'

# Run a native tool through a generated .cmd, redirecting both streams to a file.
# (PowerShell 5.1 turns native stderr into ErrorRecord noise; Start-Process is blocked here.)
function Invoke-Tool([string]$exe, [string[]]$arguments, [string]$tag) {
    $cmdFile = Join-Path $OutDir "$tag.cmd"
    $logFile = Join-Path $OutDir "$tag.log"
    $quoted = @('"' + $exe + '"') + @($arguments | ForEach-Object { '"' + $_ + '"' })
    $line = ($quoted -join ' ') + ' > "' + $logFile + '" 2>&1'
    Set-Content -Path $cmdFile -Value @('@echo off', $line, 'exit /b %ERRORLEVEL%') -Encoding ascii
    & cmd.exe /d /c $cmdFile
    $code = $LASTEXITCODE
    $text = if (Test-Path $logFile) { Get-Content $logFile } else { @() }
    return [pscustomobject]@{ Code = $code; Output = $text }
}
Set-Content -Path $Log -Value '' -Encoding utf8
$all = @()

$all += "clang:    $clang"
$all += "lld-link: $lld"
$all += "WDK:      $wdk"
$all += "SDK:      $sdk"
$all += "source:   $(Join-Path $src 'elishpcie.c')"
$all += "out:      $sys"
$all += ''

$cargs = @(
    '--driver-mode=cl', '--target=aarch64-pc-windows-msvc',
    '/c', '/kernel', '/GS-', '/O2', '/Zl', '/W3', '/Gy',
    '-Wno-ignored-pragma-intrinsic', '-Wno-microsoft-anon-tag', '-Wno-pragma-pack', '-Wno-unknown-pragmas',
    '-D_ARM64_', '-D_ARM64', '-DARM64', '-D_WIN64', '-DWINNT=1', '-D_WIN32_WINNT=0x0A00', '-DNTDDI_VERSION=0x0A000010',
    '-DPOOL_NX_OPTIN=1', '-D_KERNEL_MODE',
    "/I$wdk\Include\$V\km\crt", "/I$wdk\Include\$V\km", "/I$wdk\Include\$V\shared",
    "/I$sdk\Include\$V\shared",
    "/Fo$obj", 'elishpcie.c'
)

Push-Location $src
try {
    $r = Invoke-Tool $clang $cargs 'clang'
} finally {
    Pop-Location
}
$all += $r.Output
$all += "clang exit: $($r.Code)"
if ($r.Code -ne 0) {
    $all | Set-Content -Path $Log -Encoding utf8
    throw "clang failed ($($r.Code)), see $Log"
}

$largs = @(
    '/DRIVER', '/SUBSYSTEM:NATIVE,10.0', '/TSAWARE:NO', '/ENTRY:DriverEntry', '/MACHINE:ARM64',
    '/NODEFAULTLIB', '/RELEASE', '/OPT:REF', '/Brepro',
    "/MAP:$map", "/OUT:$sys", $obj,
    "$wdk\Lib\$V\km\ARM64\ntoskrnl.lib", "$wdk\Lib\$V\km\ARM64\hal.lib"
)
$r = Invoke-Tool $lld $largs 'lld'
$all += $r.Output
$all += "lld-link exit: $($r.Code)"
if ($r.Code -ne 0) {
    $all | Set-Content -Path $Log -Encoding utf8
    throw "lld-link failed ($($r.Code)), see $Log"
}

$all += ''
$size = (Get-Item $sys).Length
$hashSys = (Get-FileHash $sys -Algorithm SHA1).Hash
$hashSrc = (Get-FileHash (Join-Path $src 'elishpcie.c') -Algorithm SHA1).Hash
$all += ("SYS: {0} bytes" -f $size)
$all += ("SHA1 SYS:    " + $hashSys)
$all += ("SHA1 source: " + $hashSrc)
$all | Set-Content -Path $Log -Encoding utf8
$sha = @(
    ("{0}  {1}" -f $hashSys.ToLower(), $sys),
    ("{0}  {1}" -f $hashSrc.ToLower(), (Join-Path $src 'elishpcie.c'))
)
$sha | Set-Content -Path (Join-Path $root 'sha1.txt') -Encoding ascii
$sha | Set-Content -Path (Join-Path $OutDir 'sha1.txt') -Encoding ascii
$sha | Set-Content -Path (Join-Path $root 'sha1') -Encoding ascii
$sha | Set-Content -Path (Join-Path $OutDir 'sha1') -Encoding ascii
Copy-Item -Path $Log -Destination (Join-Path $OutDir 'build.log') -Force
$all | Write-Output
