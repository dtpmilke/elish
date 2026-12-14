param([string]$Address="192.0.2.1")
$ErrorActionPreference='Stop'
if($Address -notmatch '^192\.168\.1\.\d{1,3}$'){throw 'Unexpected network'}
$d=Join-Path $PSScriptRoot '../clean-install-20261206/desktop-ssh'
$remote={
$ErrorActionPreference='Stop'
$bios=(Get-CimInstance Win32_BIOS).SerialNumber
$serial=($bios -match '^(0+)?ELISH_SERIAL$')
"Machine=$env:COMPUTERNAME CPU=$env:PROCESSOR_ARCHITECTURE serial_match=$serial"
if ($env:COMPUTERNAME -ne 'EL' -or $env:PROCESSOR_ARCHITECTURE -ne 'ARM64' -or !$serial){exit 2}
$os=Get-CimInstance Win32_OperatingSystem
"Build=$($os.BuildNumber) boot=$($os.LastBootUpTime.ToString('o')) now=$((Get-Date).ToString('o'))"
Get-CimInstance Win32_PnPEntity | Where-Object {$_.PNPDeviceID -match 'NVTBB|NOVATEK' -or $_.Name -match 'touch screen|Novatek'} |Format-List Name,PNPDeviceID,Service,Present,Status,ConfigManagerErrorCode
Get-CimInstance Win32_SystemDriver |Where-Object {$_.Name -match 'nvtbb|novatek'} |Format-List Name,State,StartMode,ExitCode
Get-WinEvent -FilterHashtable @{LogName='System';StartTime=$os.LastBootUpTime} -MaxEvents 1500 -ErrorAction SilentlyContinue |Where-Object {$_.ProviderName -match 'novatek|nvtbb' -or $_.Message -match 'nvtbb|novatek' -or ($_.ProviderName -eq 'Microsoft-Windows-Kernel-Power' -and $_.Id -in 42,107,506,507)} |Select-Object -First 12 TimeCreated,ProviderName,Id,LevelDisplayName |Format-Table
}
$encoded=[Convert]::ToBase64String([Text.Encoding]::Unicode.GetBytes($remote.ToString()))
& ssh.exe -o BatchMode=yes -o ConnectTimeout=6 -o StrictHostKeyChecking=yes -o UpdateHostKeys=no -o IdentitiesOnly=yes -o HostKeyAlias=192.0.2.1 -o "UserKnownHostsFile=$d/known_hosts" -i "$d/elish-desktop" "localuser@$Address" "powershell -NoProfile -NonInteractive -EncodedCommand $encoded"
exit $LASTEXITCODE
