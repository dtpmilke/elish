import sys
sys.path.insert(0, r'C:\elish-pc\work')
from remote import run_remote_ps

query = """
$p = 'HKLM:\\SYSTEM\\CurrentControlSet\\Enum\\ACPI\\QCOM251B\\2&daba3ff&0\\Device Parameters'
Get-ItemProperty -Path $p | Format-List
if (Test-Path \"$p\\PGCM\") {
    Write-Host '=== PGCM ==='
    Get-ItemProperty -Path \"$p\\PGCM\" | Format-List
}
if (Test-Path \"$p\\SubsystemLoad\") {
    Write-Host '=== SubsystemLoad ==='
    Get-ChildItem -Path \"$p\\SubsystemLoad\" -Recurse | ForEach-Object {
        Write-Host ('Subkey: ' + $_.PSChildName)
        Get-ItemProperty -Path $_.PSPath | Format-List
    }
}
"""
rc, out, err = run_remote_ps(query)
print("STDOUT:\n" + out)
if err:
    print("STDERR:\n" + err)
