import struct
from parse_bcd_hive import RegistryHive

hive = RegistryHive(r"C:\elish-pc\work\BCD_pulled")

def find_key(nk_off, target_name):
    node = hive.parse_nk(nk_off)
    if node['name'].lower() == target_name.lower():
        return node
    for sk in node['subkeys']:
        res = find_key(sk, target_name)
        if res:
            return res
    return None

bootmgr = find_key(hive.root_cell_offset, "{9dea862c-5cdd-4e70-acc1-f32b344d4795}")
print(f"Bootmgr node offset: 0x{bootmgr['offset']:x}")

elements = find_key(bootmgr['offset'], "Elements")
print(f"Elements node offset: 0x{elements['offset']:x}, subkeys count: {len(elements['subkeys'])}")

for sk in elements['subkeys']:
    sk_node = hive.parse_nk(sk)
    print(f"  Element subkey: {sk_node['name']} at offset 0x{sk:x}")
