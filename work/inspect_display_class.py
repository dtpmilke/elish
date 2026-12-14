import sys
sys.path.append('work')
from parse_bcd_hive import RegistryHive
import struct

h = RegistryHive('work/live_hives/SYSTEM_patched')
root = h.parse_nk(h.root_cell_offset)
def find_child(nk, name):
    for sk in nk['subkeys']:
        chk = h.parse_nk(sk)
        if chk['name'].lower() == name.lower():
            return chk
    return None

cs1 = find_child(root, 'ControlSet001')
ctrl = find_child(cs1, 'Control')
cls = find_child(ctrl, 'Class')
disp = find_child(cls, '{4d36e968-e325-11ce-bfc1-08002be10318}')

for subk in ['0001', '0002', '0003']:
    node = find_child(disp, subk)
    print(f"\n=== Values in {subk} ===")
    for v in node['values']:
        val_name = v['name']
        d = v['data']
        val_str = ''
        if len(d) == 4:
            val_str = f"DWORD: {struct.unpack('<I', d)[0]}"
        else:
            try:
                s = d.decode('utf-16le').strip('\x00')
                if len(s) > 0 and all(32 <= ord(c) < 127 for c in s):
                    val_str = f"STR: {s}"
                else:
                    val_str = f"HEX: {d.hex()[:40]}"
            except:
                val_str = f"HEX: {d.hex()[:40]}"
        print(f"  {val_name} = {val_str}")
