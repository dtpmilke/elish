import sys
sys.path.insert(0, r'C:\elish-pc\work')
from remote import run_remote_ps

query = """
Get-PnpDevice | Where-Object { $_.InstanceId -match '2560|ARPC|259F|256C|2521|251B' } | 
    Select-Object InstanceId, Status, Problem, FriendlyName, Class | Format-Table -AutoSize
"""
rc, out, err = run_remote_ps(query)
print("STDOUT:\n" + out)
if err:
    print("STDERR:\n" + err)
