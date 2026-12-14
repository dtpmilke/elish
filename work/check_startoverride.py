import sys
sys.path.insert(0, r'C:\elish-pc\work')
from remote import run_remote_ps

query = r"""
foreach ($s in 'qcgpio','qcgpio_i','qcpmic','QCRPEN','qcscm','qcspmi','QcTrEE_i') {
  $k = "HKLM:\SYSTEM\CurrentControlSet\Services\$s\StartOverride"
  if (Test-Path $k) { Remove-Item $k -Force; Write-Host "снят $s" }
}
Write-Host 'StartOverride check completed.'
"""
rc, out, err = run_remote_ps(query)
print("STDOUT:\n" + out)
if err:
    print("STDERR:\n" + err)
