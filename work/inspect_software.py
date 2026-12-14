import hivex
import struct

h = hivex.Hivex('/mnt/c/elish-pc/work/SOFTWARE')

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

for p in [r"QCOM\Drivers\DxKMD", r"Qualcomm\Drivers\DxKMD", r"Microsoft\Windows\CurrentVersion\Run"]:
    n = find_node(p)
    print(f"\n=== Node: {p} ===")
    if n:
        for v in h.node_values(n):
            k = h.value_key(v)
            t, val = h.value_value(v)
            if t == 4:
                print(f"  {k} = {struct.unpack('<I', val)[0]} (DWORD)")
            elif t == 1:
                print(f"  {k} = '{val.decode('utf-16le', 'ignore').rstrip(chr(0))}' (SZ)")
            else:
                print(f"  {k} = (type {t})")
    else:
        print("  Not found.")
