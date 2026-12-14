import sys
sys.path.insert(0, r'C:\elish-pc\work')
from remote import run_remote_ps

query = """
Get-Content C:\\Windows\\inf\\setupapi.dev.log | 
    Select-String -Pattern 'QCOM2560|qcadsprpc' -Context 5,5 | 
    Select-Object -Last 30
"""
rc, out, err = run_remote_ps(query)
print("STDOUT:\n" + out)
