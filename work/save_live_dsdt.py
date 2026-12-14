import sys
sys.path.insert(0, r'C:\elish-pc\work')
from remote import run_remote_ps

query = """
$val = (Get-ItemProperty 'HKLM:\\HARDWARE\\ACPI\\DSDT\\QCOMM_\\SDM8250_\\00000003').'00000000'
[System.IO.File]::WriteAllBytes('C:\\elish\\live-DSDT.aml', $val)
Get-FileHash 'C:\\elish\\live-DSDT.aml' -Algorithm SHA1 | Format-List
"""
rc, out, err = run_remote_ps(query)
print("STDOUT:\n" + out)
