& {
$ErrorActionPreference='Stop'
$name='ElishHalProbe1312'
$sys="C:\Windows\System32\drivers\$name.sys"
$etl="C:\Windows\System32\LogFiles\$name.etl"
$key="HKLM:\SYSTEM\CurrentControlSet\Services\$name"
$sha='6777FC56B720EA7542B3C8C5A7A3200A2C61EE665739DBA459721D6A684B70C3'
$provider='{d287ef34-725a-48d0-a175-63bd5292e803}'
$os=Get-CimInstance Win32_OperatingSystem
if($os.LastBootUpTime.ToString('yyyyMMddHHmmss') -ne '20261213202220' -or (Get-CimInstance Win32_ComputerSystem).Model -ne 'Pad 5 Pro'){throw 'Different boot'}
if((Test-Path $key) -or (Test-Path $sys) -or (Test-Path $etl)){throw 'Name collision'}
$data=[Convert]::FromBase64String('DRIVER_PAYLOAD')
if([BitConverter]::ToString([Security.Cryptography.SHA256]::Create().ComputeHash($data)).Replace('-','') -ne $sha){throw 'Payload hash'}
$created=$trace=$file=$started=$false
try {
    $out=[IO.File]::Open($sys,'CreateNew','Write','None')
    $file=$true
    try {$out.Write($data,0,$data.Length)} finally {$out.Dispose()}
    if((Get-FileHash -LiteralPath $sys).Hash -ne $sha){throw 'Driver hash'}
    "DRIVER_SHA256=$sha"
    logman.exe create trace $name -p $provider 0x1 4 -o $etl -ets | Out-Null
    "TRACE_START=$LASTEXITCODE"
    if($LASTEXITCODE){throw 'Trace start'}
    $trace=$true
    sc.exe create $name type= kernel start= demand binPath= $sys | Out-Null
    "CREATE=$LASTEXITCODE"
    if($LASTEXITCODE){throw 'Service create'}
    $created=$true
    sc.exe start $name | Out-Null
    $rc=$LASTEXITCODE
    $started=($rc -eq 0)
    "START=$rc"
} finally {
    if($created){
        sc.exe stop $name | Out-Null
        $stop=$LASTEXITCODE
        "STOP=$stop"
        if($stop -eq 0 -or $stop -eq 1062){
            sc.exe delete $name | Out-Null
            "DELETE=$LASTEXITCODE"
        }
    }
    if($trace){
        logman.exe stop $name -ets | Out-Null
        $traceStop=$LASTEXITCODE
        "TRACE_STOP=$traceStop"
    }
    if($file -and !(Test-Path $key) -and (Test-Path $sys) -and ((Get-FileHash -LiteralPath $sys).Hash -eq $sha)){
        Remove-Item -LiteralPath $sys
    }
    if($trace -and $traceStop -eq 0 -and (Test-Path $etl)){
        "ETL_SHA256=$((Get-FileHash -LiteralPath $etl).Hash)"
        "ETL64="+[Convert]::ToBase64String([IO.File]::ReadAllBytes($etl))
    }
    "REMAINS=$([int](Test-Path $sys)),$([int](Test-Path $key)),$([int](Test-Path $etl))"
    "DISPLAY=$((Get-Service BasicDisplay).Status)"
}
if(!$started){exit 1}
}
