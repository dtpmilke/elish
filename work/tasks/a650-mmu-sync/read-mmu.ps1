param([Parameter(Mandatory)][ValidatePattern('^[a-zA-Z0-9.-]+$')][string]$HostAlias)
$ErrorActionPreference='Stop'
$profileDir=(Resolve-Path -LiteralPath "$PSScriptRoot/../clean-install-20261206/desktop-ssh").Path
$options=@('-o','BatchMode=yes','-o','IdentitiesOnly=yes','-o','StrictHostKeyChecking=yes','-o','UpdateHostKeys=no','-o','HostKeyAlgorithms=ssh-ed25519','-o','ConnectTimeout=6','-o',"HostKeyAlias=$HostAlias",'-o',"UserKnownHostsFile=$profileDir/known_hosts",'-i',"$profileDir/elish-desktop")
$query=@'
$ErrorActionPreference='Stop'
if((Get-CimInstance Win32_OperatingSystem).LastBootUpTime.ToString('yyyyMMddHHmmss') -ne '20261213202220' -or (Get-CimInstance Win32_ComputerSystem).Model -ne 'Pad 5 Pro'){throw 'Different boot'}
$base='HKLM:\SYSTEM\CurrentControlSet'
$id='ACPI\VEN_QCOM&DEV_2509&SUBSYS_MTP08250&REV_0002\1'
$node=Get-ItemProperty -LiteralPath "$base\Enum\$id" -Name Service,Driver
if($node.Service -ne 'qcsmmu' -or $node.Driver -notmatch '^\{4d36e97d-e325-11ce-bfc1-08002be10318\}\\\d{4}$'){throw 'Wrong MMU1 binding'}
$drv=Get-CimInstance Win32_SystemDriver -Filter "Name='qcsmmu'"
$image=$drv.PathName.Trim('"') -replace '^\\SystemRoot\\','C:\Windows\' -replace '^\\\?\?\\',''
if($drv.State -ne 'Running' -or $image -notmatch '^C:\\Windows\\System32\\(DriverStore\\FileRepository\\qcsmmu[^\\]+|drivers)\\qcsmmu[a-z0-9]*\.sys$'){throw "Check qcsmmu path $image"}
"MMU1=$id Driver=$($node.Driver) Service=$($node.Service) State=$($drv.State)"
"Path=$image Version=$((Get-Item -LiteralPath $image).VersionInfo.FileVersion)"
"SHA256=$((Get-FileHash -LiteralPath $image).Hash)"
foreach($root in "$base\Control\Class\$($node.Driver)\1","$base\Control\Class\$($node.Driver)\Parameters\1","$base\Services\qcsmmu\Parameters\1","$base\Enum\$id\Device Parameters\1"){
    foreach($pair in 'MMU_ERRATA:Type','CTXI:MAP'){
        $sub,$name=$pair.Split(':')
        $path="$root\$sub"
        if(Test-Path -LiteralPath $path){
            $value=(Get-ItemProperty -LiteralPath $path -Name $name).$name
            if($value -is [byte[]]){$value=[BitConverter]::ToString($value)}
            "$path $name=$value"
        }
    }
}
'@
$target='192.0.2.1'
Write-Output "$(Get-Date -Format o) target=$target"
$command='powershell.exe -NoProfile -NonInteractive -EncodedCommand '+[Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($query))
& ssh.exe @options "localuser@$target" $command
if($LASTEXITCODE){throw "SSH exit $LASTEXITCODE"}
