import sys
sys.path.insert(0, r'C:\elish-pc\work')
from remote import run_remote_ps

query = """
Get-ItemProperty HKLM:\\SYSTEM\\CurrentControlSet\\Services\\elishbat\\Parameters -ErrorAction SilentlyContinue | Format-List
Get-CimInstance -ClassName BatteryStatus -Namespace root\\wmi -ErrorAction SilentlyContinue | Format-List
Get-CimInstance -ClassName Win32_Battery | Format-List
"""
rc, out, err = run_remote_ps(query)
print("STDOUT:\n" + out)
if err:
    print("STDERR:\n" + err)
