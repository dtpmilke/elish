param([Parameter(Mandatory)][ValidatePattern('^[a-zA-Z0-9.-]+$')][string]$HostAlias)
$ErrorActionPreference='Stop'
$profileDir=(Resolve-Path -LiteralPath "$PSScriptRoot/../clean-install-20261206/desktop-ssh").Path
$options=@('-o','BatchMode=yes','-o','IdentitiesOnly=yes','-o','StrictHostKeyChecking=yes','-o','UpdateHostKeys=no','-o','HostKeyAlgorithms=ssh-ed25519','-o','ConnectTimeout=6','-o',"HostKeyAlias=$HostAlias",'-o',"UserKnownHostsFile=$profileDir/known_hosts",'-i',"$profileDir/elish-desktop")
$query=@'
$ErrorActionPreference='Stop'
if((Get-CimInstance Win32_OperatingSystem).LastBootUpTime.ToString('yyyyMMddHHmmss') -ne '20261213202220' -or (Get-CimInstance Win32_ComputerSystem).Model -ne 'Pad 5 Pro'){throw 'Different boot'}
$base='HKLM:\SYSTEM\CurrentControlSet'
foreach($root in "$base\Control\Class\{4d36e97d-e325-11ce-bfc1-08002be10318}\0060","$base\Control\Class\{4d36e97d-e325-11ce-bfc1-08002be10318}\0060\Parameters","$base\Services\qcsmmu\Parameters","$base\Enum\ACPI\VEN_QCOM&DEV_2509&SUBSYS_MTP08250&REV_0002\1\Device Parameters"){
    $path="$root\1\SCLCK"
    if(Test-Path -LiteralPath $path){
        $v=Get-ItemProperty -LiteralPath $path -Name Enabled
        "$path Enabled=$($v.Enabled)"
    }else{"$path absent"}
}
'@
$target='192.0.2.1'
Write-Output "$(Get-Date -Format o) target=$target"
$command='powershell.exe -NoProfile -NonInteractive -EncodedCommand '+[Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($query))
& ssh.exe @options "localuser@$target" $command
if($LASTEXITCODE){throw "SSH exit $LASTEXITCODE"}
