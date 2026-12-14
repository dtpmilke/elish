import struct
from parse_bcd_hive import RegistryHive

hive = RegistryHive(r"C:\elish-pc\work\BCD_pulled")

def inspect_obj(guid):
    print(f"\n=== Object {guid} ===")
    obj_off = None
    root = hive.parse_nk(hive.root_cell_offset)
    for sk in root['subkeys']:
        nk = hive.parse_nk(sk)
        if nk['name'] == 'Objects':
            for obj in nk['subkeys']:
                on = hive.parse_nk(obj)
                if on['name'] == guid:
                    obj_off = obj
                    break
    if not obj_off:
        print("Not found")
        return
    
    obj_nk = hive.parse_nk(obj_off)
    for sk in obj_nk['subkeys']:
        elem_nk = hive.parse_nk(sk)
        if elem_nk['name'] == 'Elements':
            for el in elem_nk['subkeys']:
                enk = hive.parse_nk(el)
                for v in enk['values']:
                    d = v['data']
                    print(f"  Element {enk['name']}: len={len(d)} hex={d[:48].hex()}...")

inspect_obj("{596fbf81-f006-11ee-9d5e-82c6af99b68e}")
inspect_obj("{9dea862c-5cdd-4e70-acc1-f32b344d4795}")
inspect_obj("{596fbf80-f006-11ee-9d5e-82c6af99b68e}")
