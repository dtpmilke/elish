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

class_node = find_node(r"ControlSet001\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}")
if class_node:
    print('Found class node!')
    for child in h.node_children(class_node):
        name = h.node_name(child)
        print(f"\n=== Subkey: {name} ===")
        for v in h.node_values(child):
            k = h.value_key(v)
            t, val = h.value_value(v)
            if t == 4: # DWORD
                dval = struct.unpack('<I', val)[0]
                if k in ['DriverDesc', 'MatchingDeviceId', 'UBWCEnable', 'ForceSeamlessBootTransition', 'DisableDCVS', 'PreventPowerCollapse', 'DisableVideo']:
                    print(f"   {k} = {dval} (DWORD)")
            elif t == 1: # SZ
                sval = val.decode('utf-16le', 'ignore').rstrip('\x00')
                if k in ['DriverDesc', 'MatchingDeviceId', 'InfPath', 'DriverVersion', 'ProviderName']:
                    print(f"   {k} = '{sval}' (SZ)")
else:
    print('Class node not found!')
