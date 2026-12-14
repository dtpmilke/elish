import hivex
import struct

h = hivex.Hivex('/mnt/c/elish-pc/work/SYSTEM')

def find_node(path):
    curr = h.root()
    parts = path.strip('\\').split('\\')
    for part in parts:
        found = None
        for child in h.node_children(curr):
            if h.node_name(child).lower() == part.lower():
                found = child
                break
        if not found:
            return None
        curr = found
    return curr

for node_num in ['0002', '0003']:
    n = find_node(rf"ControlSet001\Control\Class\{{4d36e968-e325-11ce-bfc1-08002be10318}}\{node_num}")
    print(f"\n================ FULL DUMP {node_num} ================")
    if n:
        for v in h.node_values(n):
            k = h.value_key(v)
            t, val = h.value_value(v)
            if t == 4:
                dval = struct.unpack('<I', val)[0]
                print(f"  {k} = {dval} (DWORD)")
            elif t == 1:
                sval = val.decode('utf-16le', 'ignore').rstrip('\x00')
                print(f"  {k} = '{sval}' (SZ)")
            elif t == 7: # MULTI_SZ
                mval = val.decode('utf-16le', 'ignore').rstrip('\x00').split('\x00')
                print(f"  {k} = {mval} (MULTI_SZ)")
            elif t == 3: # BINARY
                print(f"  {k} = {val.hex()} (BINARY)")
            else:
                print(f"  {k} = (type {t}, len {len(val)})")
