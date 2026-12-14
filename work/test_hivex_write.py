import hivex
import struct
import shutil

src = '/mnt/c/elish-pc/work/live_hives/SYSTEM'
dst = '/mnt/c/elish-pc/work/live_hives/SYSTEM_test'
shutil.copyfile(src, dst)

h = hivex.Hivex(dst, write=True)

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

node = find_node(r"ControlSet001\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}\0003")
print("Node:", node)

# Check existing values
vals = h.node_values(node)
val_dict = {}
for v in vals:
    k = h.value_key(v)
    t, val = h.value_value(v)
    val_dict[k] = {'key': k, 't': t, 'value': val}

print(f"Total existing values: {len(val_dict)}")
print("UBWCEnable before:", val_dict.get('UBWCEnable'))

# Update UBWCEnable to 1
val_dict['UBWCEnable'] = {'key': 'UBWCEnable', 't': 4, 'value': struct.pack('<I', 1)}
val_dict['ForceSeamlessBootTransition'] = {'key': 'ForceSeamlessBootTransition', 't': 4, 'value': struct.pack('<I', 1)}
val_dict['DisableDCVS'] = {'key': 'DisableDCVS', 't': 4, 'value': struct.pack('<I', 1)}
val_dict['DisableVideo'] = {'key': 'DisableVideo', 't': 4, 'value': struct.pack('<I', 1)}

# Set values
h.node_set_values(node, list(val_dict.values()))
h.commit(dst)
print("Committed successfully!")

# Re-open and verify
h2 = hivex.Hivex(dst)
node2 = find_node(r"ControlSet001\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}\0003")
for v in h2.node_values(node2):
    k = h2.value_key(v)
    if k in ['UBWCEnable', 'ForceSeamlessBootTransition', 'DisableDCVS', 'DisableVideo']:
        t, val = h2.value_value(v)
        print("Verified:", k, "=", struct.unpack('<I', val)[0])
