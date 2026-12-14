$ErrorActionPreference='Stop'
$root=Split-Path $PSScriptRoot -Parent
$out=Join-Path $root 'pt-check'
[void][IO.Directory]::CreateDirectory($out)
$inc='C:\Program Files (x86)\Windows Kits\10\Include\10.0.26100.0'
$vs='C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\Common7\Tools\VsDevCmd.bat'
Push-Location $out
try {
    $cmd='call "{0}" -arch=x64 -host_arch=x64 && cl /nologo /std:c11 /W4 /WX /D_AMD64_ /external:W0 /external:I"{1}\km" /external:I"{1}\shared" /external:I"{1}\um" "{2}\test_pt.c" "{2}\..\src\a650_gmu_domain.c" "{2}\..\src\ddr_owner.c" "{2}\..\src\rpmh_boot.c" /Fe:pt.exe && pt.exe' -f $vs,$inc,$PSScriptRoot
    cmd.exe /d /c $cmd
    if($LASTEXITCODE){throw 'GMU PT model failed'}
    .\pt.exe direct
    if($LASTEXITCODE){throw 'GMU PT direct model failed'}
    .\pt.exe direct ranges
    if($LASTEXITCODE){throw 'GMU PT range model failed'}
    .\pt.exe direct ranges completion
    if($LASTEXITCODE){throw 'GMU PT completion model failed'}
} finally { Pop-Location }


