$ErrorActionPreference = 'Continue'
$o = 'C:\elish\diag\audit-20261106'; New-Item -ItemType Directory -Force $o | Out-Null
# 1) службы-драйверы: старт/состояние/образ
Get-CimInstance Win32_SystemDriver | Select-Object Name,State,StartMode,PathName,Started | Sort-Object Name | Export-Csv "$o\drivers.csv" -NoTypeInformation -Encoding UTF8
# 2) значения Start/StartOverride для всех служб, где Start отличается от дефолта или есть Override
Get-ChildItem HKLM:\SYSTEM\CurrentControlSet\Services | ForEach-Object { $p = Get-ItemProperty $_.PSPath -ErrorAction SilentlyContinue; if ($p.PSObject.Properties.Name -contains 'StartOverride' -or ($p.Type -eq 1 -and $p.Start -eq 4)) { [pscustomobject]@{ Svc=$_.PSChildName; Type=$p.Type; Start=$p.Start; StartOverride=($_.GetValueNames() -contains 'StartOverride'); Image=$p.ImagePath } } } | Export-Csv "$o\svc-disabled-or-override.csv" -NoTypeInformation -Encoding UTF8
# 3) устройства PnP: не OK и отключённые
Get-PnpDevice | Where-Object { $_.Status -ne 'OK' } | Select-Object Status,Class,FriendlyName,InstanceId,Problem | Export-Csv "$o\pnp-nonok.csv" -NoTypeInformation -Encoding UTF8
# 4) все Parameters-ключи служб elish*/qc* (рекурсивно)
& { foreach ($s in 'qcpep','qcgpio','qcgpio_i','qcspmi','qcpmic','qcscm','qcpil','qcsmmu','qciommu','qcadsprpc','qcadcm','qcsubsys','qcipcc','elishbat','elishtsens','elishepss','elishwav','elishaud','elishusb','elishbl','elishpcie','elishsleepst','nvtbb','elishdod') {
  $k = "HKLM\SYSTEM\CurrentControlSet\Services\$s"
  "=== $k"; reg query $k /s 2>&1 | Select-Object -First 400
} } | Out-File "$o\svc-params.txt" -Encoding UTF8
# 5) планировщик: наши задачи
Get-ScheduledTask | Where-Object { $_.TaskPath -match 'elish' -or $_.TaskName -match 'elish|WiFi|qcw|kd' } | ForEach-Object { '{0}{1} state={2} actions={3}' -f $_.TaskPath,$_.TaskName,$_.State,(($_.Actions | ForEach-Object { $_.Execute + ' ' + $_.Arguments }) -join ';') } | Out-File "$o\tasks.txt" -Encoding UTF8
# 6) питание и схема
cmd /c 'powercfg /list 2>&1' | Out-File "$o\power-list.txt" -Encoding UTF8
cmd /c 'powercfg /q SCHEME_CURRENT 2>&1' | Out-File "$o\power-scheme-current.txt" -Encoding UTF8
reg query 'HKLM\SYSTEM\CurrentControlSet\Control\Power' /s 2>&1 | Out-File "$o\control-power.txt" -Encoding UTF8
# 7) BCD (ESP S:)
cmd /c 'bcdedit /store S:\EFI\Microsoft\Boot\BCD /enum all /v 2>&1' | Out-File "$o\bcd.txt" -Encoding UTF8
# 8) ключи elish в HKLM\SOFTWARE, Run, отключения Defender/обновлений, политика
reg query 'HKLM\SOFTWARE\elish' /s 2>&1 | Out-File "$o\sw-elish.txt" -Encoding UTF8
reg query 'HKLM\SOFTWARE\Microsoft\Windows\CurrentVersion\Run' 2>&1 | Out-File "$o\run.txt" -Encoding UTF8
reg query 'HKLM\SOFTWARE\Policies\Microsoft' /s 2>&1 | Select-Object -First 200 | Out-File "$o\policies.txt" -Encoding UTF8
# 9) ACPI: драйвер QCOM2519 PEP0 Device Parameters, Enum-параметры наших устройств
reg query 'HKLM\SYSTEM\CurrentControlSet\Enum\ACPI\QCOM2519' /s 2>&1 | Select-Object -First 200 | Out-File "$o\enum-pep.txt" -Encoding UTF8
# 10) версии/хеши драйверов в System32\drivers (qc*, elish*, nvtbb)
Get-ChildItem C:\Windows\System32\drivers\qc*.sys,C:\Windows\System32\drivers\elish*.sys,C:\Windows\System32\drivers\nvtbb*.sys -ErrorAction SilentlyContinue | ForEach-Object { '{0} {1} {2} {3}' -f $_.Name,$_.Length,(Get-FileHash $_.FullName -Algorithm SHA1).Hash.Substring(0,8),$_.LastWriteTime } | Out-File "$o\drivers-hash.txt" -Encoding UTF8
# 11) события Kernel-PnP/Kernel-Power ошибки за загрузку
Get-WinEvent -FilterHashtable @{LogName='System'; Level=1,2,3; StartTime=(Get-Date).AddHours(-3)} -MaxEvents 150 -ErrorAction SilentlyContinue | Select-Object TimeCreated,Id,ProviderName,@{n='M';e={($_.Message -split "`n")[0]}} | Export-Csv "$o\events-err.csv" -NoTypeInformation -Encoding UTF8
Get-ChildItem $o | Select-Object Name,Length | Format-Table -AutoSize | Out-String
