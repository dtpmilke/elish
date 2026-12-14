$ErrorActionPreference = 'Stop'
$stage = 'C:\Games\FO2-warp-20261125'
$game = 'C:\Games\FlatOut 2'
if (Test-Path -LiteralPath $game) { throw 'Game path already exists' }
$exe = Join-Path $stage 'setup_flatout_2_1.0_(26697).exe'
$bin = Join-Path $stage 'setup_flatout_2_1.0_(26697)-1.bin'
if ((Get-Item -LiteralPath $exe).Length -ne 827040 -or (Get-Item -LiteralPath $bin).Length -ne 2921417183) {
    throw 'Installer size mismatch'
}
$p = Start-Process -FilePath $exe -ArgumentList '/VERYSILENT','/SUPPRESSMSGBOXES','/NORESTART','/SP-',('/DIR="{0}"' -f $game),('/LOG="{0}\install-inno.log"' -f $stage) -Wait -PassThru
"INSTALL_EXIT=$($p.ExitCode)"
if ($p.ExitCode -ne 0 -or -not (Test-Path -LiteralPath "$game\FlatOut2.exe" -PathType Leaf)) { throw 'Game installation incomplete' }
Get-FileHash -LiteralPath "$game\FlatOut2.exe"
