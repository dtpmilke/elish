param([Parameter(Mandatory)][ValidatePattern('^[a-zA-Z0-9.-]+$')][string]$HostAlias)
$ErrorActionPreference='Stop'
$profileDir=(Resolve-Path -LiteralPath "$PSScriptRoot/../clean-install-20261206/desktop-ssh").Path
$options=@('-o','BatchMode=yes','-o','IdentitiesOnly=yes','-o','StrictHostKeyChecking=yes','-o','UpdateHostKeys=no','-o','HostKeyAlgorithms=ssh-ed25519','-o','ConnectTimeout=6','-o',"HostKeyAlias=$HostAlias",'-o',"UserKnownHostsFile=$profileDir/known_hosts",'-i',"$profileDir/elish-desktop")
$query=@'
$ErrorActionPreference='Stop'
Get-CimInstance Win32_ComputerSystem | Format-List Manufacturer,Model
Get-CimInstance Win32_BIOS | Format-List SerialNumber
Get-CimInstance Win32_OperatingSystem | Format-List LastBootUpTime,BuildNumber
"Admin="+([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)
"ExistingService="+(Test-Path 'HKLM:\SYSTEM\CurrentControlSet\Services\ElishHalProbe1312')
"ExistingSys="+(Test-Path 'C:\Windows\System32\drivers\ElishHalProbe1312.sys')
"ExistingTrace="+(Test-Path 'C:\Windows\System32\LogFiles\ElishHalProbe1312.etl')
Get-CimInstance Win32_PnPEntity | Where-Object { $_.PNPDeviceID -match '^ACPI\\VEN_QCOM&DEV_(253A&.*\\0|2509&.*\\1)$' } | Format-List PNPDeviceID,Service,ConfigManagerErrorCode
'@
$target='192.0.2.1'
Write-Output "$(Get-Date -Format o) target=$target"
$command='powershell.exe -NoProfile -NonInteractive -EncodedCommand '+[Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($query))
& ssh.exe @options "localuser@$target" $command
if($LASTEXITCODE){throw "SSH exit $LASTEXITCODE"}
