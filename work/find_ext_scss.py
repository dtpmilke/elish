import sys
sys.path.insert(0, r'C:\elish-pc\work')
from remote import run_remote_ps

query = """
Get-ChildItem -Path C:\\Windows\\System32\\DriverStore\\FileRepository\\qcsubsys_ext_scss* | 
    Select-Object FullName
"""
rc, out, err = run_remote_ps(query)
print("STDOUT:\n" + out)
