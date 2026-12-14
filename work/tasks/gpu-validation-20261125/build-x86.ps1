param([switch]$D3D9On12,[switch]$DgVoodoo,[switch]$DgVoodooPresent)
$ErrorActionPreference = 'Stop'
$workspace = Resolve-Path "$PSScriptRoot/../../.."
$sdk = Join-Path $workspace 'work/dev/elishpcie-gpio20/winsdk/microsoft.windows.sdk.cpp.10.0.28000.2957/c/Include/10.0.28000.0'
$vc = "${env:ProgramFiles(x86)}/Microsoft Visual Studio/2019/BuildTools/VC/Tools/MSVC/14.29.30133/include"
$objDir = Join-Path $PSScriptRoot 'x86-build'
New-Item -ItemType Directory $objDir -Force | Out-Null
$dlls = [ordered]@{
    kernel32 = @('CompareStringOrdinal','ExitProcess','GetStdHandle','GetTickCount64','lstrlenA','lstrlenW','Sleep',
                 'WideCharToMultiByte','WriteFile','GetModuleHandleW','GetLastError','ProcessIdToSessionId','GetCurrentProcessId')
    dxgi = @('CreateDXGIFactory1')
    d3d11 = @('D3D11CreateDevice')
    d3dcompiler_47 = @('D3DCompile')
    user32 = @('RegisterClassW','CreateWindowExW','DefWindowProcW','DestroyWindow','ShowWindow','PeekMessageW','DispatchMessageW','PostQuitMessage')
}
$source = "$PSScriptRoot/../codex-gpu-20261114/d3d11-draw.c"
$prefix = 'd3d11-'
$modes = 'draw','present'
if ($D3D9On12 -or $DgVoodoo -or $DgVoodooPresent) {
    $source = "$PSScriptRoot/d3d9on12.c"
    $prefix = ''
    $modes = if ($DgVoodooPresent) { 'd3d9wrapped-present' } elseif ($DgVoodoo) { 'd3d9wrapped' } else { 'd3d9on12' }
    $dlls.kernel32 += @('GetTickCount','GetModuleFileNameW','GetCommandLineW','lstrcmpW')
    $dlls.user32 += @('GetForegroundWindow','SetForegroundWindow','SetProcessDPIAware')
    $dlls.d3d9 = @('Direct3DCreate9On12','Direct3DCreate9')
}
foreach ($mode in $modes) {
    $defines = @(if ($mode -eq 'present') { '-DELISH_PRESENT' }
        elseif ($mode -eq 'd3d9wrapped') { '-DELISH_DGVOODOO' }
        elseif ($mode -eq 'd3d9wrapped-present') { '-DELISH_DGVOODOO'; '-DELISH_PRESENT_ONLY' })
    $obj = Join-Path $objDir "$mode.obj"
    $out = Join-Path $PSScriptRoot "$prefix$mode-x86.exe"
    & clang '--target=i686-pc-windows-msvc' -std=c17 -fms-extensions -O2 -fno-stack-protector -Wall -Wextra -Werror `
        -isystem "$sdk/um" -isystem "$sdk/shared" -isystem "$sdk/ucrt" -isystem $vc @defines `
        -c $source -o $obj
    if ($LASTEXITCODE) { throw 'clang failed' }
    $imports = & llvm-nm --undefined-only $obj | ForEach-Object {
        if ($_ -match '\bU\s+(?:__imp__|_)([A-Za-z0-9_]+@\d+)$') { $Matches[1] }
    }
    $libs = @(foreach ($dll in $dlls.Keys) {
        $functions = @($imports | Where-Object { ($_ -replace '@\d+$','') -in $dlls[$dll] })
        if (-not $functions) { continue }
        $def = Join-Path $objDir "$mode-$dll.def"
        $lib = Join-Path $objDir "$mode-$dll.lib"
        @("LIBRARY $dll.dll", 'EXPORTS') + $functions | Set-Content -Encoding ascii $def
        & llvm-dlltool -m i386 -k -d $def -l $lib
        if ($LASTEXITCODE) { throw "llvm-dlltool failed for $dll" }
        $lib
    })
    & lld-link '/machine:x86' /subsystem:console /entry:entry /nodefaultlib "/out:$out" $obj @libs
    if ($LASTEXITCODE) { throw 'lld-link failed' }
    Get-FileHash -LiteralPath $out
}
