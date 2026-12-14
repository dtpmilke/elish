$ErrorActionPreference='Stop'
$root=Split-Path $PSScriptRoot -Parent
$out=Join-Path $root 'mmu1-check'
[void][IO.Directory]::CreateDirectory($out)
$inc='C:\Program Files (x86)\Windows Kits\10\Include\10.0.26100.0'
$vs='C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\Common7\Tools\VsDevCmd.bat'
Push-Location $out
try {
    $cmd='call "{0}" -arch=x64 -host_arch=x64 && cl /nologo /std:c11 /W4 /WX /D_AMD64_ /external:W0 /external:I"{1}\km" /external:I"{1}\shared" /external:I"{1}\um" "{2}\test_mmu1.c" "{2}\..\src\a650_gmu_domain.c" /Fe:mmu1.exe && mmu1.exe' -f $vs,$inc,$PSScriptRoot
    cmd.exe /d /c $cmd
    if($LASTEXITCODE){throw 'MMU1 model failed'}
} finally { Pop-Location }

