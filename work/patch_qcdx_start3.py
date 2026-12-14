import hivex
import struct
import shutil

src = '/mnt/c/elish-pc/work/live_hives/SYSTEM_check'
dst = '/mnt/c/elish-pc/work/live_hives/SYSTEM_start3'
shutil.copyfile(src, dst)

h = hivex.Hivex(dst, write=True)

def find_node(path):
    curr = h.root()
    for part in path.strip('\\').split('\\'):
        found = None
        for child in h.node_children(curr):
            if h.node_name(child).lower() == part.lower():
                found = child
                break
        if not found: return None
        curr = found
    return curr

qcdx = find_node(r"ControlSet001\Services\QCDX")
assert qcdx is not None, "QCDX service node not found!"

vals = {}
for v in h.node_values(qcdx):
    k = h.value_key(v)
    t, val = h.value_value(v)
    vals[k] = {'key': k, 't': t, 'value': val}

vals['Start'] = {'key': 'Start', 't': 4, 'value': struct.pack('<I', 3)}
h.node_set_values(qcdx, list(vals.values()))
h.commit(dst)
print("Successfully set ControlSet001\\Services\\QCDX Start = 3 in SYSTEM_start3")
