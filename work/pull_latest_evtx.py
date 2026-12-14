import subprocess, os

os.makedirs('work/latest_evtx', exist_ok=True)
files = [
    'System.evtx',
    'Application.evtx',
    'Microsoft-Windows-Kernel-Boot%4Operational.evtx',
    'Microsoft-Windows-Kernel-PnP%4Driver Watchdog.evtx',
    'Microsoft-Windows-Kernel-PnP%4Device Management.evtx'
]

for f in files:
    remote_src = f'/mnt/win/Windows/System32/winevt/Logs/{f}'
    subprocess.run(['adb', 'shell', '/debug_ramdisk/su', '-c', f'cp "{remote_src}" /data/local/tmp/ && chmod 666 "/data/local/tmp/{f}"'])
    subprocess.run(['adb', 'pull', f'/data/local/tmp/{f}', f'work/latest_evtx/{f}'])
    subprocess.run(['adb', 'shell', f'rm -f "/data/local/tmp/{f}"'])

for f in files:
    p = f'work/latest_evtx/{f}'
    if os.path.exists(p):
        print(f'{f}: {os.path.getsize(p)} bytes')
