$ErrorActionPreference='Continue'
$name='ElishProbe-' + [guid]::NewGuid().ToString('N')
$path=Join-Path $env:TEMP ($name + '.etl')
Write-Host "NAME=$name PATH=$path"
logman.exe create trace $name -p Microsoft-Windows-DxgKrnl 0x841 5 -f bincirc -max 64 -bs 64 -nb 16 64 -o $path -ets
Write-Host "CREATE_EXIT=$LASTEXITCODE"
logman.exe query $name -ets
logman.exe stop $name -ets
Write-Host "STOP_EXIT=$LASTEXITCODE"
if (Test-Path -LiteralPath $path) { Remove-Item -LiteralPath $path -Force }
