'=== 3. PROBLEM PRESENT DEVICES ==='
$bad = Get-PnpDevice -PresentOnly | Where-Object { $_.Status -ne 'OK' }
if ($bad) { $bad | Select-Object Class, FriendlyName, Status, Problem, InstanceId | Format-Table -AutoSize } else { 'ALL OK' }
'=== 4. SERVICES & TASKS ==='
Get-Service QCDX, qcwlan, elishbl, elishpcie, Audiosrv, sshd -EA SilentlyContinue | Format-Table Name, Status, StartType -AutoSize
Get-ScheduledTask | Where-Object { $_.TaskPath -match 'elish' -or $_.TaskName -match 'elish' } | Format-Table TaskPath, TaskName, State -AutoSize
'=== 5. ERRORS SINCE BOOT (Display/Dxgkrnl/qcdx/qcwlan/Ntfs) ==='
$bt = (Get-CimInstance Win32_OperatingSystem).LastBootUpTime
$ev = Get-WinEvent -FilterHashtable @{LogName='System'; StartTime=$bt} -EA SilentlyContinue | Where-Object { $_.ProviderName -match 'Display|Dxgkrnl|Graphics|qcdx|qcwlan|Ntfs' -and $_.Level -le 3 }
if ($ev) { $ev | Select-Object TimeCreated, Id, ProviderName, Message | Format-List } else { 'ZERO ERRORS SINCE BOOT' }
