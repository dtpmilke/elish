$ErrorActionPreference = 'Stop'
$service = 'HKLM:\SYSTEM\CurrentControlSet\Services\QCDX'
$driver = 'C:\Windows\System32\DriverStore\FileRepository\qcdx8250.inf_arm64_a5505ccbf9897acf\qcdxkm8250.sys'
$state = Get-CimInstance Win32_SystemDriver -Filter "Name='QCDX'"
$manager = & bcdedit.exe /store 'S:\EFI\Microsoft\Boot\BCD' /enum '{bootmgr}' /v
if ($LASTEXITCODE) { throw 'Cannot read BCD boot manager' }
$debug = & bcdedit.exe /store 'S:\EFI\Microsoft\Boot\BCD' /enum '{69680f4d-d8d9-11f1-a795-000000005aad}' /v
if ($LASTEXITCODE) { throw 'Cannot read one-time BCD entry' }
$guard = (Get-ItemProperty -LiteralPath 'HKLM:\SYSTEM\CurrentControlSet\Services\elishbat' -Name Guard -ErrorAction SilentlyContinue).Guard
[ordered]@{
    machine = $env:COMPUTERNAME
    build = (Get-CimInstance Win32_OperatingSystem).BuildNumber
    ubr = (Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion').UBR
    state = $state.State
    start = (Get-ItemProperty -LiteralPath $service).Start
    override = Test-Path -LiteralPath "$service\StartOverride"
    armed = Test-Path -LiteralPath 'C:\elish\gpu\armed'
    guard = $guard
    boot_sequence = [bool]($manager -match '^bootsequence\s')
    debug_entry = [bool]($debug -match '^debug\s+Yes\s*$')
    sha256 = (Get-FileHash -LiteralPath $driver -Algorithm SHA256).Hash
    signature = (Get-AuthenticodeSignature -LiteralPath $driver).Status.ToString()
} | ConvertTo-Json -Compress
