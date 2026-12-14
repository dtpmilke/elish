param([switch]$WindowVariant, [switch]$LoaderVariant,
      [ValidatePattern('^[a-z0-9-]+\.exe$')][string]$OutputName)
$ErrorActionPreference = 'Stop'
if ($WindowVariant -and $LoaderVariant) { throw 'Build one variant at a time' }

$workspace = (Resolve-Path (Join-Path $PSScriptRoot '../../../..')).Path
$sdk = Join-Path $workspace 'work/dev/elishpcie-gpio20/winsdk/microsoft.windows.sdk.cpp.10.0.28000.2957/c/Include/10.0.28000.0'
$vc = "${env:ProgramFiles(x86)}/Microsoft Visual Studio/2019/BuildTools/VC/Tools/MSVC/14.29.30133/include"
$build = Join-Path $PSScriptRoot 'build'
$source = Join-Path $PSScriptRoot 'context-control.c'
$object = Join-Path $build 'context-control.obj'
$name = if ($OutputName) {$OutputName}
    elseif ($LoaderVariant) {'context-control-loader-x86.exe'}
    elseif ($WindowVariant) {'context-control-window-x86.exe'}
    else {'context-control-x86.exe'}
$output = Join-Path $PSScriptRoot $name
$importsByDll = @{
    kernel32 = @('WriteFile', 'GetStdHandle', 'lstrlenA', 'lstrcmpW', 'ExitProcess',
        'GetModuleHandleW', 'GetSystemTimePreciseAsFileTime', 'GetTickCount', 'Sleep',
        'GetLastError', 'GetCurrentProcessId', 'GetCommandLineW', 'LoadLibraryExW', 'GetProcAddress', 'FreeLibrary')
    user32 = @('RegisterClassW', 'CreateWindowExW', 'DefWindowProcW', 'DestroyWindow',
        'ShowWindow', 'GetSystemMetrics', 'PeekMessageW', 'DispatchMessageW')
    d3d9 = @('Direct3DCreate9On12')
}

if ($LoaderVariant) { $importsByDll.Remove('d3d9') }
[string[]]$defines = @(if ($LoaderVariant) { '-DELISH_DYNAMIC_D3D9' })
New-Item -ItemType Directory -Force -Path $build | Out-Null
& clang '--target=i686-pc-windows-msvc' -std=c17 -fms-extensions -O2 -fno-stack-protector -Wall -Wextra -Werror `
    @defines `
    -isystem "$sdk/um" -isystem "$sdk/shared" -isystem "$sdk/ucrt" -isystem $vc `
    -c $source -o $object
if ($LASTEXITCODE) { throw 'clang failed' }

$undefined = & llvm-nm --undefined-only $object
if ($LASTEXITCODE) { throw 'llvm-nm failed' }
$libraries = foreach ($dll in ($importsByDll.Keys | Sort-Object)) {
    $functions = foreach ($line in $undefined) {
        if ($line -match '\bU\s+(?:__imp__|_)([A-Za-z0-9_]+)@(\d+)$' -and $Matches[1] -cin $importsByDll[$dll]) {
            "$($Matches[1])@$($Matches[2])"
        }
    }
    $definition = Join-Path $build "$dll.def"
    $library = Join-Path $build "$dll.lib"
    @("LIBRARY $dll.dll", 'EXPORTS') + @($functions) | Set-Content -Encoding ascii -LiteralPath $definition
    & llvm-dlltool -m i386 -k -d $definition -l $library
    if ($LASTEXITCODE) { throw "llvm-dlltool failed for $dll" }
    $library
}

& lld-link '/machine:x86' /subsystem:console /entry:entry /nodefaultlib /Brepro "/out:$output" $object @libraries
if ($LASTEXITCODE) { throw 'lld-link failed' }
Get-FileHash -Algorithm SHA256 -LiteralPath $output
