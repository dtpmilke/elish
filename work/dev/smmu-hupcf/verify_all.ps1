$smmu = 'C:\Windows\System32\DriverStore\FileRepository\qcsmmu8250.inf_arm64_326da5121bfa3145\qcsmmu8250.sys'
$gpu  = 'C:\Windows\System32\DriverStore\FileRepository\qcdx8250.inf_arm64_a5505ccbf9897acf\qcdxkm8250.sys'
"SMMU SHA1: $((Get-FileHash -Algorithm SHA1 $smmu).Hash) SIG=$((Get-AuthenticodeSignature $smmu).Status)"
"GPU  SHA1: $((Get-FileHash -Algorithm SHA1 $gpu).Hash) SIG=$((Get-AuthenticodeSignature $gpu).Status)"
'---DEVICES---'
Get-PnpDevice -PresentOnly | Where-Object { $_.FriendlyName -match 'Adreno|TSENS|SMMU|QCA6390' -or $_.InstanceId -match 'ELISHTSENS|VEN_17CB&DEV_1101' } | Select-Object Status, Problem, FriendlyName | Format-Table -AutoSize
'---THERMALS---'
$r = Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Services\elishtsens\Readings' -EA SilentlyContinue
$g = (Get-ItemProperty 'HKLM:\SYSTEM\CurrentControlSet\Services\elishtsens' -EA SilentlyContinue).Guard
"Guard=$g Status=$($r.Status) ThermState=$($r.ThermState) ThermTmax=$([math]::Round($r.ThermTmax/1000,1))C GPU0=$([math]::Round($r.'gpuss-0'/1000,1))C Prime=$([math]::Round($r.'cpu-1-7'/1000,1))C"
'---SERVICES---'
Get-Service QCDX, qcsmmu, elishtsens, elishepss, elishbl, qcwlan, sshd -EA SilentlyContinue | Format-Table Name, Status, StartType -AutoSize
