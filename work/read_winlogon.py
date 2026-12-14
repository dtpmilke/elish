import sys
sys.path.append(r"C:\elish-pc\work")
from parse_bcd_hive import RegistryHive

hive = RegistryHive(r"C:\elish-pc\work\SOFTWARE")
print("SOFTWARE hive loaded.")

def find_subnode(node, name):
    for sk_off in node['subkeys']:
        sub = hive.parse_nk(sk_off)
        if sub and sub['name'].lower() == name.lower():
            return sub
    return None

def get_node_by_path(path):
    parts = [p for p in path.split('\\') if p]
    curr = hive.parse_nk(hive.root_cell_offset)
    for p in parts:
        curr = find_subnode(curr, p)
        if not curr:
            return None
    return curr

wl = get_node_by_path(r"Microsoft\Windows NT\CurrentVersion\Winlogon")
if wl:
    print(f"=== WINLOGON VALUES (total {len(wl['values'])}) ===")
    for v in wl['values']:
        name = v['name']
        vtype = v['type']
        d = v['data']
        # Format string or dword
        val_str = ""
        if vtype in (1, 2): # REG_SZ, REG_EXPAND_SZ
            try:
                val_str = d.decode('utf-16le').strip('\x00')
            except:
                val_str = d.decode('latin1', 'ignore')
        elif vtype == 4: # REG_DWORD
            import struct
            val_str = str(struct.unpack('<I', d[:4])[0]) if len(d) >= 4 else d.hex()
        else:
            val_str = d.hex()
        print(f"  {name} : {val_str}")
else:
    print("Winlogon key NOT found!")
