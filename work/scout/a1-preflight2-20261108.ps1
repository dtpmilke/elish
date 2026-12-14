$ErrorActionPreference='Continue'
Write-Output "=== A1-PREFLIGHT-2 $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') ==="
Write-Output "--- qcpep .sys hash ---"
$pep = Get-ChildItem 'C:\Windows\System32\DriverStore\FileRepository' -Directory -Filter 'qcpep*' -ErrorAction SilentlyContinue
foreach ($d in $pep) {
  Write-Output ("DIR: " + $d.FullName)
  Get-ChildItem $d.FullName -Filter '*.sys' -ErrorAction SilentlyContinue | ForEach-Object {
    Write-Output ("  " + $_.Name + " SHA1=" + (Get-FileHash -Algorithm SHA1 $_.FullName).Hash)
  }
}
$pepSvc = Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Services\qcpep' -ErrorAction SilentlyContinue
if ($pepSvc) { Write-Output ("qcpep service ImagePath=" + $pepSvc.ImagePath + " Start=" + $pepSvc.Start) }
Write-Output "--- QCOM253A node search ---"
$all = Get-PnpDevice -ErrorAction SilentlyContinue
Write-Output ("total PnP nodes visible: " + $all.Count)
$m = $all | Where-Object { $_.InstanceId -match 'QCOM' }
foreach ($d in $m) { Write-Output ($d.InstanceId + ' | ' + $d.Status + ' | ' + $d.FriendlyName) }
Write-Output '=== PREFLIGHT2_DONE ==='
