import sys
sys.path.append(r"C:\elish-pc\work")
from parse_bcd_hive import RegistryHive

hive = RegistryHive(r"C:\elish-pc\work\SOFTWARE")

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

node = get_node_by_path(r"QCOM\Drivers\DxKMD")
print("=== HKLM\\SOFTWARE\\QCOM\\Drivers\\DxKMD ===")
if node:
    for v in node['values']:
        name = v['name']
        vtype = v['type']
        d = v['data']
        val_str = ""
        if vtype == 4:
            import struct
            val_str = str(struct.unpack('<I', d[:4])[0]) if len(d) >= 4 else d.hex()
        else:
            val_str = d.hex()
        print(f"  {name} = {val_str}")
else:
    print("Key NOT found in SOFTWARE hive!")
