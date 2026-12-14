param([Parameter(Mandatory)][ValidatePattern('^[a-zA-Z0-9.-]+$')][string]$HostAlias)
$ErrorActionPreference='Stop'
$profileDir=(Resolve-Path -LiteralPath "$PSScriptRoot/../clean-install-20261206/desktop-ssh").Path
$options=@('-o','BatchMode=yes','-o','IdentitiesOnly=yes','-o','StrictHostKeyChecking=yes','-o','UpdateHostKeys=no','-o','HostKeyAlgorithms=ssh-ed25519','-o','ConnectTimeout=6','-o',"HostKeyAlias=$HostAlias",'-o',"UserKnownHostsFile=$profileDir/known_hosts",'-i',"$profileDir/elish-desktop")
$query=@'
$ErrorActionPreference='Stop'
if((Get-CimInstance Win32_OperatingSystem).LastBootUpTime.ToString('yyyyMMddHHmmss') -ne '20261213202220' -or (Get-CimInstance Win32_ComputerSystem).Model -ne 'Pad 5 Pro'){throw 'Different boot'}
foreach($route in '0x04\0x00','0x10\0x01','0x04\0x02','0x04\0x03'){
    $path="HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e97d-e325-11ce-bfc1-08002be10318}\0060\1\S2CB\0x03\$route"
    $map=(Get-ItemProperty -LiteralPath $path -Name MAP).MAP
    if($map -isnot [byte[]]){throw 'Invalid S2CB type'}
    "$route MAP="+[BitConverter]::ToString($map)
}
'@
$target='192.0.2.1'
Write-Output "$(Get-Date -Format o) target=$target"
$command='powershell.exe -NoProfile -NonInteractive -EncodedCommand '+[Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($query))
& ssh.exe @options "localuser@$target" $command
if($LASTEXITCODE){throw "SSH exit $LASTEXITCODE"}
