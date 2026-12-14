$ErrorActionPreference = 'Stop'
$os = Get-CimInstance Win32_OperatingSystem
$ver = Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion'
$cpu = Get-CimInstance Win32_Processor
"HOST=$env:COMPUTERNAME USER=$env:USERNAME"
"NOW=$((Get-Date).ToString('o')) BOOT=$($os.LastBootUpTime.ToString('o'))"
"OS=$($os.Caption) RELEASE=$($ver.DisplayVersion) BUILD=$($os.BuildNumber).$($ver.UBR) CPU_ARCH=$($cpu.Architecture) (12=ARM64)"
Get-PnpDevice -PresentOnly -Class Display |
    Select-Object FriendlyName,Status,Problem,InstanceId |
    Format-List | Out-String -Width 240
sc.exe query QCDX
$dir = 'C:\Games\FlatOut 2'
$exe = Join-Path $dir 'FlatOut2.exe'
"GAME_DIR=$dir PRESENT=$(Test-Path -LiteralPath $dir -PathType Container)"
"GAME_EXE=$exe PRESENT=$(Test-Path -LiteralPath $exe -PathType Leaf)"
cmd.exe /d /c 'dir /a "C:\Games"'
