$ErrorActionPreference = 'Stop'
$os = Get-CimInstance Win32_OperatingSystem
$ver = Get-ItemProperty 'HKLM:\SOFTWARE\Microsoft\Windows NT\CurrentVersion'
$cpu = Get-CimInstance Win32_Processor
$gpu = @(Get-PnpDevice -PresentOnly -Class Display | Where-Object FriendlyName -like '*Adreno*650*')
$svc = Get-CimInstance Win32_SystemDriver -Filter "Name='QCDX'"
"HOST=$env:COMPUTERNAME BUILD=$($os.BuildNumber).$($ver.UBR) ARCH=$($cpu.Architecture) QCDX=$($svc.State)"
if ($env:COMPUTERNAME -ne 'REDACTED' -or $cpu.Architecture -ne 12 -or $gpu.Count -ne 1 -or
    $gpu[0].Status -ne 'OK' -or $svc.State -ne 'Running') { throw 'Unexpected Windows or GPU state' }
$path = $svc.PathName.Trim('"') -replace '^\\SystemRoot', $env:SystemRoot
$path = $path -replace '^\\\?\?\\', ''
if ($path -match '^System32\\') { $path = Join-Path $env:SystemRoot $path }
$sha = (Get-FileHash -LiteralPath $path -Algorithm SHA256).Hash
"QCDX_SHA256=$sha"
if ($sha -ne '30D72E11DC727BF30CD55786F6908720338BCEA988383E924CEE0F9B446F26B6') { throw 'Not p2j' }
Get-ChildItem -LiteralPath 'C:\Games' -Directory | Select-Object -First 20 -ExpandProperty Name
'NFSU_PREFLIGHT_OK'
