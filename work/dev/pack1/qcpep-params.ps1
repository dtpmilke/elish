$ErrorActionPreference = 'Continue'
foreach ($k in 'HKLM\SYSTEM\CurrentControlSet\Services\qcpep','HKLM\SYSTEM\CurrentControlSet\Services\qcpep\Parameters') {
  "=== $k"
  reg query $k /s 2>&1 | Where-Object { $_ -match 'EnableProcessorManagement|EnableAcpiLpiPEP|DisableSystemLPM|WPPEnabled|DisablePEPQDSSLogs|HWDRIPS|load_state|REG_|Start|ImagePath|^HKEY' } | Select-Object -First 70
}
'--- sha1 qcpep:'
$img = (Get-ItemProperty HKLM:\SYSTEM\CurrentControlSet\Services\qcpep).ImagePath
$img
Get-ChildItem C:\Windows\System32\DriverStore\FileRepository\qcpep*\qcpep8250.sys* -ErrorAction SilentlyContinue | ForEach-Object { '{0} {1} {2}' -f $_.Name, $_.Length, (Get-FileHash $_.FullName -Algorithm SHA1).Hash.Substring(0,8) }
