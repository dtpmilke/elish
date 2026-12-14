import struct
from parse_bcd_hive import RegistryHive, walk

for name in ["BCD_pre_bootseq", "BCD_pre_clean", "BCD_pre"]:
    path = f"C:\\elish-pc\\work\\{name}"
    print(f"=== {name} ===")
    try:
        hive = RegistryHive(path)
        root = hive.parse_nk(hive.root_cell_offset)
        # Search for 23000006 or Objects
        def check_resume(nk_offset, path=""):
            node = hive.parse_nk(nk_offset)
            p = f"{path}\\{node['name']}" if path else node['name']
            if '23000006' in node['name']:
                print(f"FOUND 23000006 in {p}!")
            for v in node['values']:
                pass
            for sk in node['subkeys']:
                check_resume(sk, p)
        check_resume(hive.root_cell_offset)
        print(f"Finished checking {name}")
    except Exception as e:
        print(f"Error {name}: {e}")
