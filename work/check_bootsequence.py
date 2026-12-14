from parse_bcd_hive import RegistryHive

hive = RegistryHive(r"C:\elish-pc\work\BCD_pulled")

root = hive.parse_nk(hive.root_cell_offset)
for sk in root['subkeys']:
    nk = hive.parse_nk(sk)
    if nk['name'] == 'Objects':
        for obj in nk['subkeys']:
            on = hive.parse_nk(obj)
            if on['name'] == '{9dea862c-5cdd-4e70-acc1-f32b344d4795}':
                for elem_k in on['subkeys']:
                    enk = hive.parse_nk(elem_k)
                    if enk['name'] == 'Elements':
                        for el in enk['subkeys']:
                            e = hive.parse_nk(el)
                            print("Bootmgr Element:", e['name'])
