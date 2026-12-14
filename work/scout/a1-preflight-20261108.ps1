$ErrorActionPreference='Continue'
Write-Output "=== A1-PREFLIGHT $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') ==="
Write-Output "--- boot ---"
$os = Get-CimInstance Win32_OperatingSystem
Write-Output ("LastBoot: " + $os.LastBootUpTime)
Write-Output "--- QCDX service ---"
$q = Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Services\QCDX' -ErrorAction SilentlyContinue
if ($q) { Write-Output ("QCDX Start=" + $q.Start + " Type=" + $q.Type + " ImagePath=" + $q.ImagePath) } else { Write-Output 'QCDX service key MISSING' }
Write-Output "--- qcdxkm8250.sys in DriverStore ---"
$sys = 'C:\Windows\System32\DriverStore\FileRepository\qcdx8250.inf_arm64_a5505ccbf9897acf\qcdxkm8250.sys'
if (Test-Path $sys) {
  $h = (Get-FileHash -Algorithm SHA1 $sys).Hash
  Write-Output ("SHA1: " + $h)
  $sig = Get-AuthenticodeSignature $sys
  Write-Output ("SigStatus: " + $sig.Status)
  $mbn = Join-Path (Split-Path $sys) 'qcdxkmsuc8280.mbn'
  if (Test-Path $mbn) { Write-Output ("MBN SHA1: " + (Get-FileHash -Algorithm SHA1 $mbn).Hash) } else { Write-Output 'MBN MISSING' }
} else { Write-Output 'SYS MISSING at expected path' }
Write-Output "--- elishgpu ---"
$e = Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Services\elishgpu' -ErrorAction SilentlyContinue
if ($e) { Write-Output ("elishgpu Start=" + $e.Start + " StageB=" + $e.StageB + " Guard=" + $e.Guard + " ConfigFlags=" + $e.ConfigFlags) } else { Write-Output 'elishgpu key MISSING' }
Write-Output "--- qcpep (pnputil) ---"
$pd = pnputil.exe /enum-drivers
$blocks = ($pd -join "`n") -split "`n`n"
foreach ($b in $blocks) { if ($b -match 'qcpep') { Write-Output $b } }
Write-Output "--- elishbat Guard ---"
$bat = Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Services\elishbat' -ErrorAction SilentlyContinue
if ($bat) { Write-Output ("elishbat Guard=" + $bat.Guard) } else { Write-Output 'elishbat key MISSING' }
Write-Output "--- PnP QCOM253A ---"
$dev = Get-PnpDevice -ErrorAction SilentlyContinue | Where-Object { $_.InstanceId -like '*QCOM253A*' }
foreach ($d in $dev) { Write-Output ($d.InstanceId + ' Status=' + $d.Status + ' Problem=' + $d.Problem + ' ProblemCode=' + ('0x{0:X8}' -f [int]$d.ProblemCode)) }
Write-Output '=== PREFLIGHT_DONE ==='
