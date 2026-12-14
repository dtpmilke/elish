import hivex
import struct

h = hivex.Hivex('/mnt/c/elish-pc/work/live_hives/SYSTEM')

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

n = find_node(r"ControlSet001\Control\GraphicsDrivers")
if n:
    for v in h.node_values(n):
        k = h.value_key(v)
        t, val = h.value_value(v)
        if t == 4:
            print(f"  {k} = {struct.unpack('<I', val)[0]}")
        else:
            print(f"  {k} (type {t})")
