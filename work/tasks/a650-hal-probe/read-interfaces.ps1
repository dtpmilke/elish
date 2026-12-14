param([Parameter(Mandatory)][ValidatePattern('^[a-zA-Z0-9.-]+$')][string]$HostAlias)
$ErrorActionPreference='Stop'
$profileDir=(Resolve-Path -LiteralPath "$PSScriptRoot/../clean-install-20261206/desktop-ssh").Path
$options=@('-o','BatchMode=yes','-o','IdentitiesOnly=yes','-o','StrictHostKeyChecking=yes','-o','UpdateHostKeys=no','-o','HostKeyAlgorithms=ssh-ed25519','-o','ConnectTimeout=6','-o',"HostKeyAlias=$HostAlias",'-o',"UserKnownHostsFile=$profileDir/known_hosts",'-i',"$profileDir/elish-desktop")
$query=@'
$version=Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion' -Name CurrentBuild,UBR,DisplayVersion
"Build=$($version.CurrentBuild).$($version.UBR) DisplayVersion=$($version.DisplayVersion) Arch=$env:PROCESSOR_ARCHITECTURE"
foreach($instance in 'ACPI\VEN_QCOM&DEV_253A&SUBSYS_MTP08250&REV_0D1E\0','ACPI\VEN_QCOM&DEV_2509&SUBSYS_MTP08250&REV_0002\1'){
    $details=pnputil.exe /enum-devices /instanceid $instance /interfaces
    if($LASTEXITCODE){exit $LASTEXITCODE}
    'PNP64='+[Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes(($details -join [Environment]::NewLine)))
}
'@
$target='192.0.2.1'
Write-Output "$(Get-Date -Format o) target=$target"
$command='powershell.exe -NoProfile -NonInteractive -EncodedCommand '+[Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($query))
& ssh.exe @options "localuser@$target" $command | ForEach-Object {
    if($_ -like 'PNP64=*'){[Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($_.Substring(6)))}else{$_}
}
if($LASTEXITCODE){throw "SSH exit $LASTEXITCODE"}
