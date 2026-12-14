import sys
sys.path.insert(0, r'C:\elish-pc\work')
from remote import run_remote_ps

query = r"""
$reg = 'HKLM\SYSTEM\CurrentControlSet\Enum\ACPI\QCOM251B\2&daba3ff&0\Device Parameters'

reg add "$reg\PGCM" /v BaseAddress /t REG_DWORD /d 0x88C00000 /f
reg add "$reg\PGCM" /v Size /t REG_DWORD /d 0x05500000 /f

reg add "$reg\SubsystemLoad\SLPI" /v MemoryAddress /t REG_DWORD /d 0x88C00000 /f
reg add "$reg\SubsystemLoad\SLPI" /v MemoryReservation /t REG_DWORD /d 0x02F00000 /f
reg add "$reg\SubsystemLoad\SLPI" /v MemoryAlignment /t REG_DWORD /d 0x00100000 /f

# Verify
reg query "$reg\PGCM"
reg query "$reg\SubsystemLoad\SLPI"
"""
rc, out, err = run_remote_ps(query)
print("STDOUT:\n" + out)
if err:
    print("STDERR:\n" + err)
