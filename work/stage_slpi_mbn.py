import sys
sys.path.insert(0, r'C:\elish-pc\work')
from remote import run_remote_ps

query = """
$dstDir = 'C:\\Windows\\System32\\DriverStore\\FileRepository\\qcsubsys_ext_scss8250.inf_arm64_eee917f073d65a95'
$target = "$dstDir\\qcslpi8250.mbn"
$src = 'C:\\elish\\slpi\\slpi-elish.mbn'

# Take ownership of dir and file
takeown /f $dstDir
takeown /f $target
icacls $dstDir /grant "*S-1-5-32-544:F" /t
icacls $target /grant "*S-1-5-32-544:F"

# Backup original if not yet backed up
if (-not (Test-Path "$target.orig")) {
    Copy-Item $target "$target.orig" -Force
}

# Copy elish SLPI image
Copy-Item $src $target -Force

# Verify
Get-FileHash $target -Algorithm SHA1 | Format-List
"""
rc, out, err = run_remote_ps(query)
print("STDOUT:\n" + out)
if err:
    print("STDERR:\n" + err)
