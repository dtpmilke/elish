import hivex
import struct

h = hivex.Hivex('/mnt/c/elish-pc/work/live_hives/SYSTEM_current')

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

def dump_node(path):
    node = find_node(path)
    print(f"\n=== NODE: {path} ===")
    if not node:
        print("  [NOT FOUND]")
        return
    for v in h.node_values(node):
        k = h.value_key(v)
        t, val = h.value_value(v)
        if t in (4, 5): # DWORD / DWORD_BIG_ENDIAN
            v_val = struct.unpack('<I', val)[0] if len(val) == 4 else val
            print(f"  {k} (DWORD) = {v_val} (0x{v_val:x})")
        elif t in (1, 2): # REG_SZ, REG_EXPAND_SZ
            try:
                s = val.decode('utf-16le').strip('\x00')
                print(f"  {k} (SZ) = '{s}'")
            except:
                print(f"  {k} (SZ raw) = {val}")
        elif t == 11: # QWORD
            v_val = struct.unpack('<Q', val)[0] if len(val) == 8 else val
            print(f"  {k} (QWORD) = {v_val}")
        else:
            print(f"  {k} (type {t}) = {len(val)} bytes")

dump_node(r"ControlSet001\Services\QCDX")
dump_node(r"ControlSet001\Services\BasicDisplay")
dump_node(r"ControlSet001\Services\elishgpu")
dump_node(r"ControlSet001\Services\elishtsens")
dump_node(r"ControlSet001\Services\elishsleepst")
dump_node(r"ControlSet001\Control\CrashControl")

class_path = r"ControlSet001\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}"
class_node = find_node(class_path)
if class_node:
    for c in h.node_children(class_node):
        name = h.node_name(c)
        if name.isdigit() or name.startswith('00'):
            dump_node(f"{class_path}\\{name}")
