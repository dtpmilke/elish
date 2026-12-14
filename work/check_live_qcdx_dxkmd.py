import sys
sys.path.append('work')
from parse_bcd_hive import RegistryHive
import struct
import subprocess

ADB = r"C:\Users\localuser\AppData\Local\Microsoft\WinGet\Packages\Google.PlatformTools_Microsoft.Winget.Source_8wekyb3d8bbwe\platform-tools\adb.exe"

# Mount /mnt/win if needed
subprocess.run([ADB, '-s', 'ELISH_SERIAL', 'shell', '/debug_ramdisk/su', '-c', 'mkdir -p /mnt/win && /system_ext/bin/mount.ntfs /dev/block/sda36 /mnt/win 2>/dev/null || true'])

# Pull SYSTEM and SOFTWARE to inspect
subprocess.run([ADB, '-s', 'ELISH_SERIAL', 'pull', '/mnt/win/Windows/System32/config/SYSTEM', 'work/live_hives/SYSTEM_check'])
subprocess.run([ADB, '-s', 'ELISH_SERIAL', 'pull', '/mnt/win/Windows/System32/config/SOFTWARE', 'work/live_hives/SOFTWARE_check'])

# Check QCDX Start in SYSTEM_check
h_sys = RegistryHive('work/live_hives/SYSTEM_check')
root = h_sys.parse_nk(h_sys.root_cell_offset)
def find_child(h, nk, name):
    for sk in nk['subkeys']:
        chk = h.parse_nk(sk)
        if chk['name'].lower() == name.lower():
            return chk
    return None

cs1 = find_child(h_sys, root, 'ControlSet001')
svcs = find_child(h_sys, cs1, 'Services')
qcdx = find_child(h_sys, svcs, 'QCDX')
start_val = None
for v in qcdx['values']:
    if v['name'].lower() == 'start':
        start_val = struct.unpack('<I', v['data'])[0]
print(f"Current QCDX Start in live SYSTEM: {start_val}")

# Check DxKMD in SOFTWARE_check
h_soft = RegistryHive('work/live_hives/SOFTWARE_check')
root_s = h_soft.parse_nk(h_soft.root_cell_offset)
qcom = find_child(h_soft, root_s, 'QCOM')
if qcom:
    drv = find_child(h_soft, qcom, 'Drivers')
    if drv:
        dxkmd = find_child(h_soft, drv, 'DxKMD')
        if dxkmd:
            print("DxKMD values in live SOFTWARE:")
            for v in dxkmd['values']:
                d = v['data']
                if len(d) == 4:
                    print(f"  {v['name']} = {struct.unpack('<I', d)[0]}")
                else:
                    print(f"  {v['name']} = {d.hex()[:20]}")
