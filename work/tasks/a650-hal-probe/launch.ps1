$HostAlias='192.0.2.1'
$ErrorActionPreference='Stop'
$profileDir=(Resolve-Path -LiteralPath "$PSScriptRoot/../clean-install-20261206/desktop-ssh").Path
$options=@('-o','BatchMode=yes','-o','IdentitiesOnly=yes','-o','StrictHostKeyChecking=yes','-o','UpdateHostKeys=no','-o','HostKeyAlgorithms=ssh-ed25519','-o','ConnectTimeout=6','-o',"HostKeyAlias=$HostAlias",'-o',"UserKnownHostsFile=$profileDir/known_hosts",'-i',"$profileDir/elish-desktop")
$sys=(Resolve-Path -LiteralPath "$PSScriptRoot/../../dev/signed/ElishHalProbe-20261213.sys").Path
if((Get-FileHash $sys).Hash -ne '6777FC56B720EA7542B3C8C5A7A3200A2C61EE665739DBA459721D6A684B70C3' -or (Get-AuthenticodeSignature $sys).Status -ne 'Valid'){throw 'Signature or hash'}
$script=Get-Content -Raw -LiteralPath "$PSScriptRoot/session.ps1"
$inputText=$script.Replace('DRIVER_PAYLOAD',[Convert]::ToBase64String([IO.File]::ReadAllBytes($sys)))
[void][scriptblock]::Create($inputText)
New-Item -ItemType File -Path "$PSScriptRoot/run.attempt" -Value (Get-Date -Format o) | Out-Null
$lines=@(($inputText.TrimEnd()+[Environment]::NewLine) | ssh.exe @options 'localuser@192.0.2.1' 'powershell.exe -NoProfile -NonInteractive -Command -' | ForEach-Object {
    if($_ -like 'ETL64=*'){
        [IO.File]::WriteAllBytes("$PSScriptRoot/probe.etl",[Convert]::FromBase64String($_.Substring(6)))
        "LOCAL_SHA256=$((Get-FileHash -LiteralPath "$PSScriptRoot/probe.etl").Hash)"
    }else{$_}
})
$rc=$LASTEXITCODE
$lines
$hash=(Get-FileHash -LiteralPath "$PSScriptRoot/probe.etl").Hash
if($lines -notcontains "ETL_SHA256=$hash" -or $lines -notcontains "LOCAL_SHA256=$hash" -or $lines -notcontains 'TRACE_STOP=0'){throw 'ETL unconfirmed'}
$cleanup=(Get-Content -Raw -LiteralPath "$PSScriptRoot/confirm.ps1").Replace('EXPECTED_HASH',$hash)
$result=@($cleanup.TrimEnd()+[Environment]::NewLine | ssh.exe @options 'localuser@192.0.2.1' 'powershell.exe -NoProfile -NonInteractive -Command -')
$result
if($LASTEXITCODE -or $result -notcontains 'REMAINS=0,0,0' -or $result -notcontains 'DISPLAY=Running'){throw 'Check cleanup'}
if($rc -or $lines -notcontains 'START=0'){throw "Session exit $rc"}
