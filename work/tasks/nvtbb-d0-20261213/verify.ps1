$ErrorActionPreference='Stop'
Set-Location $PSScriptRoot
$dir=Join-Path $PSScriptRoot ('out-'+(Get-Date -Format 'yyyyMMdd-HHmmss'))
New-Item -ItemType Directory $dir|Out-Null
python -B test_d0.py $dir
if($LASTEXITCODE){throw 'D0 regression'}
& clang -std=c11 -Wall -Wextra -Werror test.c -o "$dir/test.exe"
if($LASTEXITCODE){throw 'host compile'}
& "$dir/test.exe"
if($LASTEXITCODE){throw 'host tests'}
$log='../touch-20261213/20261213-130441/nvtbb.log'
if((Get-FileHash $log).Hash -ne '22B7B6FCB6E40783D466456791B3C5F765579C1DB70741CA73D24BFEF242A54E'){throw 'log hash'}
$rows=Get-Content $log|Select-Object -Skip 7734 -First 379
if(($rows -match 'fw reset state').Count -ne 108 -or !($rows -match 'reload 100: ok') -or ($rows -match 'frames: ').Count -ne 200 -or ($rows -match 'report [0-9]+:').Count -ne 40){throw 'log mismatch'}
'PASS: historical markers, 108 reset states, reload 100, frame/report limits 200/40'
& .\build.ps1 -OutDir $dir | Select-Object -Last 8
$sys=Join-Path $dir 'nvtbb-recovery.unsigned.sys'
$b=[IO.File]::ReadAllBytes($sys)
$pe=[BitConverter]::ToInt32($b,60)
if([BitConverter]::ToUInt16($b,$pe+4) -ne 0xaa64 -or [BitConverter]::ToUInt16($b,$pe+92) -ne 1){throw 'Not ARM64 native'}
"PASS: ARM64 $sys SHA256=$((Get-FileHash $sys).Hash)"
