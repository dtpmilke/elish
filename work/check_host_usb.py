import subprocess

cmd = """
Get-PnpDevice -PresentOnly | Where-Object { $_.Class -match 'USB|Ports|Android' } | 
    Select-Object Status, InstanceId, FriendlyName | Format-Table -AutoSize
"""
res = subprocess.run(['powershell', '-NoProfile', '-Command', cmd], capture_output=True, text=True)
print(res.stdout)
