import sys
sys.path.insert(0, r'C:\elish-pc\work')
from remote import run_remote_ps

query = """
Get-ChildItem -Path HKLM:\\HARDWARE\\ACPI\\DSDT -Recurse | 
    Where-Object { -not $_.PSIsContainer } | 
    ForEach-Object { 
        $p = $_.PSPath
        $val = Get-ItemProperty -Path $p
        Write-Host $p
        $val.PSObject.Properties | Where-Object { $_.Name -notmatch '^PS' } | Format-Table Name, Value
    }
"""
rc, out, err = run_remote_ps(query)
print("STDOUT:\n" + out)
if err:
    print("STDERR:\n" + err)
