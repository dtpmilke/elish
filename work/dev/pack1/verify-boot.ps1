$ErrorActionPreference = 'Continue'
'boot: ' + (Get-CimInstance Win32_OperatingSystem).LastBootUpTime
$k = Get-ChildItem 'HKLM:\HARDWARE\ACPI\DSDT' -Recurse -ErrorAction SilentlyContinue | Where-Object { $_.GetValueNames() -contains '00000000' } | Select-Object -First 1
$b = $k.GetValue('00000000'); $sha = [Security.Cryptography.SHA1]::Create(); [IO.File]::WriteAllBytes('C:\elish\diag\dsdt-live2.aml', $b)
$fl = 0x63120,0x063299,0x06343D,0x0635E2,0x063787,0x063928,0x063AC5,0x063C62,0x063E01
'DSDT len=' + $b.Length + ' flagbytes(D2,C3x8)=' + (($fl | ForEach-Object { $b[$_] }) -join ',')
'qcpep sha1: ' + (Get-FileHash 'C:\Windows\System32\DriverStore\FileRepository\qcpep.wd8250.inf_arm64_5946bbfc6d49db89\qcpep8250.sys' -Algorithm SHA1).Hash.Substring(0,8)
'--- wifi log tail:'
Get-Content C:\Windows\elish-wifi.log -Tail 6 -ErrorAction SilentlyContinue
'--- ElishPcie Res (gpio20 diag):'
(Get-ItemProperty HKLM:\SYSTEM\CurrentControlSet\Services\ElishPcie -ErrorAction SilentlyContinue) | Select-Object Mode | Out-String
Get-Service qcpep,elishbat,elishtsens,nvtbb,elishwav | Format-Table Name,Status -AutoSize | Out-String
