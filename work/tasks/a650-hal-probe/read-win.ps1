param([ValidateSet('el.local','192.0.2.1','192.0.2.1','192.0.2.1','192.0.2.1','192.0.2.1','192.0.2.1')][string]$Address='el.local')
$ErrorActionPreference='Stop'
$root=(Resolve-Path -LiteralPath "$PSScriptRoot/../../..").Path
$options=@('-o','BatchMode=yes','-o','IdentitiesOnly=yes','-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=5','-o','HostKeyAlias=192.0.2.1','-o',"UserKnownHostsFile=$root/secrets/known_hosts.elish",'-i',"$root/secrets/elish_ed25519")
$query=@'
Get-CimInstance Win32_ComputerSystem | Format-List Manufacturer,Model
Get-CimInstance Win32_OperatingSystem | Format-List Caption,Version,BuildNumber,OSArchitecture
Get-CimInstance Win32_PnPEntity | Where-Object { $_.PNPDeviceID -match '^ACPI\\VEN_QCOM&DEV_(253A&.*\\0|2509&.*\\1)$' -or $_.Service -eq 'BasicDisplay' } | Format-List Name,PNPDeviceID,Service,Status,ConfigManagerErrorCode
Get-CimInstance Win32_SystemDriver -Filter "Name='BasicDisplay'" | Format-List Name,State,Started
'@
$target=$Address
$known=@(Get-NetNeighbor -AddressFamily IPv4 -ErrorAction SilentlyContinue | Where-Object {$_.LinkLayerAddress -eq '02:00:00:00:00:00' -and $_.State -eq 'Reachable'} | Select-Object -ExpandProperty IPAddress -Unique)
if($known.Count -eq 1){$target=$known[0]}
Write-Output "$(Get-Date -Format o) target=$target"
$command='powershell.exe -NoProfile -NonInteractive -EncodedCommand '+[Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($query))
& ssh.exe @options "user@$target" $command
if($LASTEXITCODE){throw "SSH exit $LASTEXITCODE"}
