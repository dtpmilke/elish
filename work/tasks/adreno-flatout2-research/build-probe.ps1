param([switch]$Direct,[switch]$ConfigOnly,[switch]$D3D12Trace,[switch]$ExternalCapture)
$ErrorActionPreference = 'Stop'
if (@($Direct,$ConfigOnly,$D3D12Trace,$ExternalCapture).Where({$_}).Count -gt 1) { throw 'Choose one build mode' }
$root = Resolve-Path "$PSScriptRoot/../../.."
$sdk = Join-Path $root 'work/dev/elishpcie-gpio20/winsdk/microsoft.windows.sdk.cpp.10.0.28000.2957/c/Include/10.0.28000.0'
$vc = "${env:ProgramFiles(x86)}/Microsoft Visual Studio/2019/BuildTools/VC/Tools/MSVC/14.29.30133/include"
$out = Join-Path $PSScriptRoot 'ab-build'
New-Item -ItemType Directory $out -Force | Out-Null
$dlls = [ordered]@{
    kernel32 = 'ExitProcess','GetStdHandle','GetTickCount','lstrlenA','WideCharToMultiByte','WriteFile','GetModuleHandleW','GetModuleFileNameW','GetCurrentProcessId','GetCurrentThreadId','Sleep'
    user32 = 'RegisterClassW','CreateWindowExW','DefWindowProcW','DestroyWindow','ShowWindow','PeekMessageW','DispatchMessageW','PostQuitMessage','SetProcessDPIAware','AdjustWindowRect','SetForegroundWindow','GetForegroundWindow','ClientToScreen','WindowFromPoint','GetDC','ReleaseDC'
    gdi32 = 'GetPixel'
    d3d9 = 'Direct3DCreate9'
}
$source = if ($Direct) { 'direct' } else { 'probe' }
$name = if ($ExternalCapture) { 'probe-capture' } elseif ($D3D12Trace) { 'probe-trace' } else { $source }
$defines = @(if ($D3D12Trace -or $ExternalCapture) { '-DELISH_D3D12_TRACE' }
             if ($ExternalCapture) { '-DELISH_EXTERNAL_CAPTURE' })
if ($Direct) {
    $dlls.kernel32 += 'GetCommandLineW','lstrlenW'
    $dlls.d3d11 = 'D3D11CreateDevice'
}
if (!$ConfigOnly) {
$obj = "$out/$name.obj"
& clang --target=i686-pc-windows-msvc -std=c17 -fms-extensions -O2 -fno-stack-protector -Wall -Wextra -Werror `
    -isystem "$sdk/um" -isystem "$sdk/shared" -isystem "$sdk/ucrt" -isystem $vc @defines -c "$PSScriptRoot/$source.c" -o $obj
if ($LASTEXITCODE) { throw 'clang failed' }
$imports = & llvm-nm --undefined-only $obj | ForEach-Object { if ($_ -match '\bU\s+(?:__imp__|_)([A-Za-z0-9_]+@\d+)$') { $Matches[1] } }
if ($LASTEXITCODE) { throw 'llvm-nm failed' }
$libs = @(foreach ($dll in $dlls.Keys) {
    $functions = @($imports | Where-Object { ($_ -replace '@\d+$','') -in $dlls[$dll] })
    if (!$functions) { continue }
    @("LIBRARY $dll.dll",'EXPORTS') + $functions | Set-Content -Encoding ascii "$out/$name-$dll.def"
    & llvm-dlltool -m i386 -k -d "$out/$name-$dll.def" -l "$out/$name-$dll.lib"
    if ($LASTEXITCODE) { throw "llvm-dlltool failed for $dll" }
    "$out/$name-$dll.lib"
})
& lld-link /machine:x86 /subsystem:console /entry:entry /nodefaultlib "/out:$out/$name.exe" $obj @libs
if ($LASTEXITCODE) { throw 'lld-link failed' }
}
if ($Direct -or $D3D12Trace -or $ExternalCapture) { Get-FileHash "$out/$name.exe" | Format-List Hash,Path; return }

$base = [IO.File]::ReadAllText("$root/work/dgVoodoo.conf")
function Set-Config([string]$InputText,[string]$Key,[string]$Value) {
    $rx = [regex]("(?m)^($([regex]::Escape($Key))[ \t]*=[ \t]*)[^\r\n]*")
    if ($rx.Matches($InputText).Count -ne 1) { throw "Unexpected config key $Key" }
    $rx.Replace($InputText, ('${1}' + $Value))
}
$base = Set-Config $base FullScreenMode false
$base = Set-Config $base AppControlledScreenMode false
$base = Set-Config $base WindowedAttributes ''
$base = Set-Config $base dgVoodooWatermark false
$hw = Set-Config $base OutputAPI d3d11_fl11_0
$sw = Set-Config $base OutputAPI d3d11warp
$d12 = Set-Config $base OutputAPI d3d12_fl11_0
if ($hw -ceq $sw -or (Set-Config $hw OutputAPI d3d11warp) -cne $sw) { throw 'A/B config mismatch' }
if ($hw -ceq $d12 -or (Set-Config $d12 OutputAPI d3d11_fl11_0) -cne $hw) { throw 'D3D12 config mismatch' }
[IO.File]::WriteAllText("$out/fl11.conf",$hw,[Text.Encoding]::ASCII)
[IO.File]::WriteAllText("$out/warp.conf",$sw,[Text.Encoding]::ASCII)
[IO.File]::WriteAllText("$out/d3d12.conf",$d12,[Text.Encoding]::ASCII)
Get-FileHash "$out/probe.exe","$out/fl11.conf","$out/warp.conf","$out/d3d12.conf" | Format-List Hash,Path
