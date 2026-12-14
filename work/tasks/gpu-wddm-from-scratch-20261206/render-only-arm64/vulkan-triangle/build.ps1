[CmdletBinding()]
param([ValidateSet('arm64', 'x64')][string]$Architecture = 'arm64')

$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$deps = Join-Path $root 'out\deps'
$headers = Join-Path $deps 'Vulkan-Headers-1.3.290\include'
$dxc = Join-Path $deps 'dxc\bin\x64\dxc.exe'
$shader = Join-Path $root '..\triangle\triangle.hlsl'
$source = Join-Path $root 'vulkan_triangle.cpp'
$out = Join-Path $root "out\$Architecture"

if (!(Test-Path -LiteralPath (Join-Path $headers 'vulkan\vulkan_core.h')) -or !(Test-Path -LiteralPath $dxc)) {
    throw 'Missing Vulkan-Headers or DXC. See SPEC.md for pinned build dependencies.'
}
$vswhere = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio\Installer\vswhere.exe'
$component = if ($Architecture -eq 'arm64') { 'ARM64' } else { 'x86.x64' }
$vsPath = & $vswhere -latest -products '*' -requires "Microsoft.VisualStudio.Component.VC.Tools.$component" -property installationPath
if (!$vsPath) { throw "Visual Studio tools are missing for $Architecture" }
$vcvars = Join-Path $vsPath 'VC\Auxiliary\Build\vcvarsall.bat'
$vcArch = if ($Architecture -eq 'arm64') { 'x64_arm64' } else { 'x64' }

New-Item -ItemType Directory -Force -Path $out | Out-Null
& $dxc -spirv '-fspv-target-env=vulkan1.0' -WX -T vs_6_0 -E VSMain -Fh (Join-Path $out 'vertex_spirv.h') -Vn vertexSpirv $shader
if ($LASTEXITCODE) { throw 'Vertex shader compilation failed' }
& $dxc -spirv '-fspv-target-env=vulkan1.0' -WX -T ps_6_0 -E PSMain -Fh (Join-Path $out 'fragment_spirv.h') -Vn fragmentSpirv $shader
if ($LASTEXITCODE) { throw 'Fragment shader compilation failed' }

$exports = [regex]::Matches([IO.File]::ReadAllText($source), '\b(vk[A-Z]\w*)\s*\(') |
    ForEach-Object { $_.Groups[1].Value } | Sort-Object -Unique
@('LIBRARY vulkan-1.dll'; 'EXPORTS'; $exports) | Set-Content -LiteralPath (Join-Path $out 'vulkan-1.def') -Encoding Ascii

Push-Location -LiteralPath $out
try {
    $command = ('call "{0}" {1} && lib /nologo /def:vulkan-1.def /machine:{2} /out:vulkan-1.lib && cl /nologo /std:c++20 /EHsc /W4 /WX /O2 /MT /I . /I "{3}" "{4}" /Fe:vulkan-triangle.exe /link /INCREMENTAL:NO vulkan-1.lib' -f $vcvars, $vcArch, $Architecture, $headers, $source)
    & cmd.exe /d /s /c $command
    if ($LASTEXITCODE) { throw "Vulkan triangle build failed for $Architecture" }
} finally {
    Pop-Location
}

Get-FileHash -LiteralPath (Join-Path $out 'vulkan-triangle.exe')
