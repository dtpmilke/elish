$k = 'HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}\0002'
Get-ItemProperty $k | Select-Object *cache*, *flush*, *ubwc*, *tlb* | Format-List
$k3 = 'HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}\0003'
Get-ItemProperty $k3 | Select-Object *cache*, *flush*, *ubwc*, *tlb* | Format-List
