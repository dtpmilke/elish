import sys
sys.path.insert(0, r'C:\elish-pc\work')
from remote import run_remote_ps

query = """
Get-FileHash C:\\Windows\\System32\\drivers\\qcpep8250.sys -Algorithm SHA1 | Format-List
"""
rc, out, err = run_remote_ps(query)
print("STDOUT:\n" + out)
