from parse_bcd_hive import RegistryHive

hive = RegistryHive(r"C:\elish-pc\work\BCD_after_boot")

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
elem_key = find_key(bootmgr['offset'], "Elements")
print(f"Elements count in bootmgr after boot: {len(elem_key['subkeys'])}")
for sk in elem_key['subkeys']:
    node = hive.parse_nk(sk)
    print(f"  {node['name']}")
