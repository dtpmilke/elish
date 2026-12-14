from parse_bcd_hive import RegistryHive

hive = RegistryHive(r"C:\elish-pc\work\BCD_clean")
root = hive.parse_nk(hive.root_cell_offset)
print(f"Root: {root['name']}, Subkeys: {len(root['subkeys'])}")

def walk(nk_offset, path=""):
    node = hive.parse_nk(nk_offset)
    p = f"{path}\\{node['name']}" if path else node['name']
    
    for v in node['values']:
        d = v['data']
        s = ""
        try:
            s = d.decode('utf-16le').strip('\x00')
        except:
            pass
        if 'Elements' in p:
            print(f"{p} -> {v['name']} = {s or d.hex()}")

    for sk_off in node['subkeys']:
        walk(sk_off, p)

walk(hive.root_cell_offset)
