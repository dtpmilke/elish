import sys
sys.path.insert(0, r'C:\elish-pc\work')
from remote import run_remote_ps

query = """
$dstDir = 'C:\\Windows\\System32\\DriverStore\\FileRepository\\qcpep.wd8250.inf_arm64_5946bbfc6d49db89'
$target = "$dstDir\\qcpep8250.sys"
$src = 'C:\\elish\\drivers\\pep\\qcpep8250.icb3-slpi.signed.sys'

# Take ownership and grant permissions
takeown /f $dstDir
takeown /f $target
icacls $dstDir /grant "*S-1-5-32-544:F" /t
icacls $target /grant "*S-1-5-32-544:F"

# Backup original if not yet backed up
if (-not (Test-Path "$target.pre-slpi")) {
    Copy-Item $target "$target.pre-slpi" -Force
}

# Copy new signed qcpep with SLPI enabled
Copy-Item $src $target -Force

# Verify
Get-FileHash $target -Algorithm SHA1 | Format-List
Get-AuthenticodeSignature $target | Format-List
"""
rc, out, err = run_remote_ps(query)
print("STDOUT:\n" + out)
if err:
    print("STDERR:\n" + err)
