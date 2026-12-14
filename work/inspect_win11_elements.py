from parse_bcd_hive import RegistryHive
import struct

hive = RegistryHive(r"C:\elish-pc\work\BCD_clean")

def print_obj(obj_guid):
    def find_key(nk_off, target_name):
        node = hive.parse_nk(nk_off)
        if node['name'].lower() == target_name.lower():
            return node
        for sk in node['subkeys']:
            res = find_key(sk, target_name)
            if res:
                return res
        return None

    obj = find_key(hive.root_cell_offset, obj_guid)
    if not obj:
        print(f"Object {obj_guid} not found")
        return
    elem_key = find_key(obj['offset'], "Elements")
    print(f"Elements in {obj_guid}: count={len(elem_key['subkeys'])}")
    for sk in elem_key['subkeys']:
        node = hive.parse_nk(sk)
        vals = node['values']
        val_str = ""
        if vals:
            d = vals[0]['data']
            try:
                val_str = d.decode('utf-16le').strip('\x00')
            except:
                val_str = d.hex()
        print(f"  {node['name']}: {val_str}")

print("=== Windows 11 ===")
print_obj("{596fbf81-f006-11ee-9d5e-82c6af99b68e}")
print("=== Windows 11 (kd) ===")
print_obj("{69680f4d-d8d9-11f1-a795-000000005aad}")
