$ErrorActionPreference = 'Continue'

function L($s) { Write-Output $s }

L "=== PREFLIGHT 0.10 $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') ==="
L ("Host: " + $env:COMPUTERNAME)
L ("OS:   " + (Get-CimInstance Win32_OperatingSystem).Caption + " " + (Get-CimInstance Win32_OperatingSystem).Version)

L ""
L "=== [0.5] QCDX service ==="
$q = Get-ItemProperty -Path "HKLM:\SYSTEM\CurrentControlSet\Services\QCDX" -ErrorAction SilentlyContinue
if ($q) {
  L ("Start = " + $q.Start)
  L ("Type = " + $q.Type)
  L ("ImagePath = " + $q.ImagePath)
} else {
  L "QCDX key NOT FOUND"
}

L ""
L "=== [0.4] elishgpu service ==="
$eg = Get-ItemProperty -Path "HKLM:\SYSTEM\CurrentControlSet\Services\elishgpu" -ErrorAction SilentlyContinue
if ($eg) {
  foreach ($n in @('Start','Type','ErrorControl','ImagePath','StageB','Guard','ConfigFlags')) {
    $v = $eg.$n
    if ($null -ne $v) { L ("elishgpu." + $n + " = " + $v) }
  }
} else {
  L "elishgpu key NOT FOUND"
}

L ""
L "=== [0.2/0.3] qcdx8250 driver in DriverStore (pnputil) ==="
$pu = pnputil /enum-drivers 2>&1
$pu | Select-String -Pattern "qcdx8250" -Context 3,8 | ForEach-Object { L $_ }

L ""
L "=== qcpep driver version (pnputil) ==="
$pu | Select-String -Pattern "qcpep" -Context 2,4 | ForEach-Object { L $_ }

L ""
L "=== [0.6/0.7] installed qcdxkm8250.sys sha1 + sibling files ==="
$files = Get-ChildItem -Path "C:\Windows\System32\DriverStore\FileRepository" -Recurse -Filter "qcdxkm8250.sys" -ErrorAction SilentlyContinue
if ($files) {
  foreach ($f in $files) {
    $h = Get-FileHash -Algorithm SHA1 $f.FullName
    L ($f.FullName)
    L ("  sha1 = " + $h.Hash)
    $fp = Split-Path $f.FullName -Parent
    L ("  dir = " + $fp)
    Get-ChildItem $fp | ForEach-Object { L ("    " + $_.Name) }
  }
} else {
  L "qcdxkm8250.sys NOT FOUND in DriverStore"
}

L ""
L "=== GPU PnP device (Code 32?) ==="
Get-PnpDevice -ErrorAction SilentlyContinue | Where-Object { $_.InstanceId -like "*QCOM*253A*" } | ForEach-Object {
  L ("Status=" + $_.Status + " Problem=" + $_.Problem + " Friendly=" + $_.FriendlyName)
  L ("  InstanceId=" + $_.InstanceId)
}

L ""
L "=== DONE ==="
