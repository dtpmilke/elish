$ErrorActionPreference='Stop'
$dir=(New-Item -ItemType Directory -Path (Join-Path $PSScriptRoot ([guid]::NewGuid().ToString()))).FullName
$bytes=[IO.File]::ReadAllBytes((Resolve-Path "$PSScriptRoot/../../dev/signed/ElishHalProbe-20261213.sys").Path)
$s=(Get-Content -LiteralPath "$PSScriptRoot/session.ps1" -Raw).Replace('DRIVER_PAYLOAD',[Convert]::ToBase64String($bytes))
$s=$s.Replace('C:\Windows\System32\drivers\',$dir+'\').Replace('C:\Windows\System32\LogFiles\',$dir+'\').Replace('HKLM:\SYSTEM\CurrentControlSet\Services\',$dir+'\')
$s=$s.Replace('sc.exe ','Invoke-FakeService ').Replace('logman.exe ','Invoke-FakeTrace ').Replace('Get-CimInstance ','Get-FakeModel ').Replace('Get-Service BasicDisplay','Get-FakeModel').Replace('exit 1','return')
if($s -match 'HKLM|C:\\Windows|sc\.exe|logman\.exe'){throw 'unsafe mock'}
function Get-FakeModel { [pscustomobject]@{Model='Pad 5 Pro';LastBootUpTime=[datetime]'2026-12-13 20:22:20';Status='Running'} }
function Invoke-FakeService {
    $global:LASTEXITCODE=0
    switch($args[0]){
        'create' {[IO.File]::WriteAllText($key,'mock')}
        'start' {$global:LASTEXITCODE=$fail}
        'stop' {if($fail){$global:LASTEXITCODE=1062}}
        'delete' {Remove-Item -LiteralPath $key}
    }
}
function Invoke-FakeTrace {
    $global:LASTEXITCODE=0
    if($args[0] -eq 'create'){[IO.File]::WriteAllText($etl,'mock')}
}
foreach($fail in 0,577){
    $lines=@(& ([scriptblock]::Create($s)))
    $lines
    if($lines -notcontains "START=$fail" -or $lines -notcontains 'REMAINS=0,0,1'){throw 'staging'}
    $confirm=(Get-Content -Raw "$PSScriptRoot/confirm.ps1").Replace('C:\Windows\System32\drivers\',$dir+'\').Replace('C:\Windows\System32\LogFiles\',$dir+'\').Replace('HKLM:\SYSTEM\CurrentControlSet\Services\',$dir+'\').Replace('Get-CimInstance ','Get-FakeModel ').Replace('Get-Service BasicDisplay','Get-FakeModel')
    if($confirm -match 'HKLM|C:\\Windows'){throw 'unsafe'}
    try {& ([scriptblock]::Create($confirm));throw 'bad hash accepted'} catch {if($_.Exception.Message -ne 'ETL mismatch'){throw}}
    $result=@(& ([scriptblock]::Create($confirm.Replace('EXPECTED_HASH','EC864FE99B539704B8872AC591067EF22D836A8D942087F2DBA274B301EBE6E5'))))
    $result
    if($result -notcontains 'REMAINS=0,0,0' -or (Get-ChildItem -LiteralPath $dir)){throw 'cleanup'}
}
'PASS'
