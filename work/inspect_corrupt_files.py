import subprocess

adb = r'C:\Users\localuser\AppData\Local\Microsoft\WinGet\Packages\Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe\platform-tools\adb.exe'

paths = [
    '/mnt/win/Windows/elishnt.log',
    '/mnt/win/ProgramData/Microsoft/"Windows Defender"/Support'
]

for p in paths:
    cmd = f'ls -ld {p}'
    res = subprocess.run([adb, '-s', 'ELISH_SERIAL', 'shell', '/debug_ramdisk/su', '-c', cmd], capture_output=True, text=True)
    print(f'=== {p} ===')
    print('STDOUT:', res.stdout)
    print('STDERR:', res.stderr)
