import subprocess

adb = r'C:\Users\localuser\AppData\Local\Microsoft\WinGet\Packages\Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe\platform-tools\adb.exe'
res = subprocess.run([adb, '-s', 'ELISH_SERIAL', 'shell', '/debug_ramdisk/su', '-c', 'cat "/mnt/win/Windows/System32/Tasks/{B08EE1C0-1212-4416-8BD9-4A3B767DDFAD}"'], capture_output=True)
print(res.stdout.decode('utf-16le', errors='replace'))
