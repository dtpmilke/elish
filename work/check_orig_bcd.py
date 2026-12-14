from parse_bcd_hive import RegistryHive

hive_orig = RegistryHive(r"C:\elish-pc\work\BCD_pre_bootseq")
root_orig = hive_orig.parse_nk(hive_orig.root_cell_offset)
print(f"Original BCD Root: {root_orig['name']}, Subkeys: {len(root_orig['subkeys'])}")

for sk in root_orig['subkeys']:
    nk = hive_orig.parse_nk(sk)
    if nk['name'] == 'Objects':
        print(f"Original BCD has {len(nk['subkeys'])} objects:")
        for obj in nk['subkeys']:
            on = hive_orig.parse_nk(obj)
            print(" ", on['name'])
