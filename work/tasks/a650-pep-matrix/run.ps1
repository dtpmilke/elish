$ErrorActionPreference='Stop'
Push-Location "$PSScriptRoot\..\..\.."
try {
    $list=rg --files --no-ignore -i work data backup archive release -g '*pep*.sys' -g '!**/secrets/**' | Where-Object {$_ -match 'qcpep|qcpower'}
    if($LASTEXITCODE -or !$list){throw 'inventory failed'}
    $list | Sort-Object | Set-Content "$PSScriptRoot\files.txt" -Encoding utf8
    python -B "$PSScriptRoot\matrix.py"
    if($LASTEXITCODE){throw 'analysis failed'}
} finally {Pop-Location}
