param([Parameter(Mandatory)][ValidatePattern('^[a-zA-Z0-9.-]+$')][string]$HostAlias)
$ErrorActionPreference='Stop'
$profileDir=(Resolve-Path -LiteralPath "$PSScriptRoot/../clean-install-20261206/desktop-ssh").Path
$options=@('-o','BatchMode=yes','-o','IdentitiesOnly=yes','-o','StrictHostKeyChecking=yes','-o','UpdateHostKeys=no','-o','HostKeyAlgorithms=ssh-ed25519','-o','ConnectTimeout=6','-o',"HostKeyAlias=$HostAlias",'-o',"UserKnownHostsFile=$profileDir/known_hosts",'-i',"$profileDir/elish-desktop")
$query=@'
Get-CimInstance Win32_ComputerSystem | Format-List Manufacturer,Model
Get-CimInstance Win32_OperatingSystem | Format-List Caption,Version,BuildNumber,OSArchitecture
Get-CimInstance Win32_PnPEntity | Where-Object { $_.PNPDeviceID -match '^ACPI\\VEN_QCOM&DEV_(253A&.*\\0|2509&.*\\1)$' -or $_.Service -eq 'BasicDisplay' } | Format-List Name,PNPDeviceID,Service,Status,ConfigManagerErrorCode
Get-CimInstance Win32_SystemDriver -Filter "Name='BasicDisplay'" | Format-List Name,State,Started
'@
$target='192.0.2.1'
Write-Output "$(Get-Date -Format o) target=$target"
$command='powershell.exe -NoProfile -NonInteractive -EncodedCommand '+[Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($query))
& ssh.exe @options "localuser@$target" $command
if($LASTEXITCODE){throw "SSH exit $LASTEXITCODE"}
