$ErrorActionPreference = 'Continue'
$b = 'C:\elish\pkg\backup-lpm'; New-Item -ItemType Directory -Force $b | Out-Null
$kp = 'HKLM\SYSTEM\CurrentControlSet\Enum\ACPI\QCOM2519\2&daba3ff&0\Device Parameters\Parameters'
reg export $kp "$b\qcpep-Enum-Parameters-before.reg" /y | Out-Null
$k = 'HKLM:\SYSTEM\CurrentControlSet\Enum\ACPI\QCOM2519\2&daba3ff&0\Device Parameters\Parameters'
$p = Get-ItemProperty -LiteralPath $k; "before: LPIPEP=$($p.EnableACPILPIPEP) SysLPM_dis=$($p.DisableSystemLPM) EPM=$($p.EnableProcessorManagement)"
try {
  New-ItemProperty -LiteralPath $k -Name EnableACPILPIPEP -Value 1 -PropertyType DWord -Force -ErrorAction Stop | Out-Null
  New-ItemProperty -LiteralPath $k -Name DisableSystemLPM -Value 0 -PropertyType DWord -Force -ErrorAction Stop | Out-Null
} catch { "ОШИБКА записи: $_" }
$h = [Microsoft.Win32.Registry]::LocalMachine.OpenSubKey('SYSTEM\CurrentControlSet\Enum\ACPI\QCOM2519\2&daba3ff&0\Device Parameters\Parameters'); if ($h) { $h.Flush(); $h.Close() }
$p = Get-ItemProperty -LiteralPath $k; "after: LPIPEP=$($p.EnableACPILPIPEP) SysLPM_dis=$($p.DisableSystemLPM) EPM=$($p.EnableProcessorManagement)"
Write-VolumeCache -DriveLetter C
'ok'
