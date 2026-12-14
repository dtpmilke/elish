import sys
sys.path.insert(0, r'C:\elish-pc\work')
from remote import run_remote_ps

query = """
$p = 'C:\\Windows\\System32\\DriverStore\\FileRepository\\qcpep.wd8250.inf_arm64_5946bbfc6d49db89\\qcpep8250.sys'
$bytes = [System.IO.File]::ReadAllBytes($p)
$str = [System.Text.Encoding]::Unicode.GetString($bytes)
$hasSensors = $str.Contains('Sensors')
$hasSensorX = $str.Contains('SensorX')
Write-Host ('has Sensors: ' + $hasSensors)
Write-Host ('has SensorX: ' + $hasSensorX)
"""
rc, out, err = run_remote_ps(query)
print("STDOUT:\n" + out)
if err:
    print("STDERR:\n" + err)
