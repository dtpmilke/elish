$ErrorActionPreference = 'SilentlyContinue'
$p = 'C:\Windows\System32\DriverStore\FileRepository\qcdx8250.inf_arm64_a5505ccbf9897acf\qcdxkm8250.sys'

'=== FILE ==='
if (Test-Path $p) {
  $i = Get-Item $p
  'SHA1=' + (Get-FileHash -Algorithm SHA1 $p).Hash
  'SIZE=' + $i.Length
  'VER=' + $i.VersionInfo.FileVersion
} else { 'MISSING' }

'=== SIGNATURE ==='
$sig = Get-AuthenticodeSignature $p
'SIGSTATUS=' + $sig.Status
'SIGSUBJECT=' + $sig.SignerCertificate.Subject

'=== CATALOG ==='
$cat = 'C:\Windows\System32\DriverStore\FileRepository\qcdx8250.inf_arm64_a5505ccbf9897acf\qcdx8250.cat'
if (Test-Path $cat) {
  $c = Get-AuthenticodeSignature $cat
  'CATSTATUS=' + $c.Status
  'CATSUBJECT=' + $c.SignerCertificate.Subject
} else { 'CAT_MISSING' }

'=== BCD ==='
$b = & bcdedit /enum '{current}' 2>&1
$b | Where-Object { $_ -match 'testsigning|nointegritychecks|integrityservices|winpe|flighting|bootmenupolicy' }

'=== SECUREBOOT ==='
try { 'SECUREBOOT=' + (Confirm-SecureBootUEFI) } catch { 'SECUREBOOT=ERR: ' + $_.Exception.Message }

'=== CSA / CodeIntegrity ==='
$ci = Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Control\CI\Policy' -ErrorAction SilentlyContinue
'TESTING=' + $ci.Testing   # 1 = testsigning active
'WHQL=' + $ci.WhqlSettings

'=== QCDX ==='
'START=' + (Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Services\QCDX' -Name Start).Start
$d = Get-PnpDevice -InstanceId 'ACPI\VEN_QCOM&DEV_253A&SUBSYS_MTP08250&REV_011E\0'
'PNP=' + $d.Status + '|' + $d.Problem + '|' + $d.ProblemDescription
'done'
