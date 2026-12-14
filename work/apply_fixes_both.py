import hivex
import struct

def patch_system():
    sys_path = '/mnt/c/elish-pc/work/live_hives/SYSTEM'
    h = hivex.Hivex(sys_path, write=True)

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

    target_values = {
        'UBWCEnable': (4, struct.pack('<I', 1)),
        'ForceSeamlessBootTransition': (4, struct.pack('<I', 1)),
        'DisableDCVS': (4, struct.pack('<I', 1)),
        'DisableVideo': (4, struct.pack('<I', 1)),
        'PreventPowerCollapse': (4, struct.pack('<I', 1)),
        'ForceActive': (4, struct.pack('<I', 1)),
        'DDRHighestBankBit': (4, struct.pack('<I', 15)),
    }

    for subkey in ['0002', '0003']:
        node = find_node(rf"ControlSet001\Control\Class\{{4d36e968-e325-11ce-bfc1-08002be10318}}\{subkey}")
        if not node:
            print(f"ERROR: Node {subkey} not found!")
            continue

        existing_vals = {}
        for v in h.node_values(node):
            k = h.value_key(v)
            t, val = h.value_value(v)
            existing_vals[k] = {'key': k, 't': t, 'value': val}

        for k, (t, val) in target_values.items():
            existing_vals[k] = {'key': k, 't': t, 'value': val}

        h.node_set_values(node, list(existing_vals.values()))
        print(f"Patched {subkey} successfully!")

    # Disable elishgpu driver service
    elishgpu = find_node(r"ControlSet001\Services\elishgpu")
    if elishgpu:
        vals = {}
        for v in h.node_values(elishgpu):
            k = h.value_key(v)
            t, val = h.value_value(v)
            vals[k] = {'key': k, 't': t, 'value': val}
        vals['Start'] = {'key': 'Start', 't': 4, 'value': struct.pack('<I', 4)}
        h.node_set_values(elishgpu, list(vals.values()))
        print("Disabled elishgpu service (Start=4)!")

    h.commit(sys_path)
    print("SYSTEM hive committed successfully!")

def patch_software():
    soft_path = '/mnt/c/elish-pc/work/live_hives/SOFTWARE'
    h = hivex.Hivex(soft_path, write=True)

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

    target_values = {
        'UBWCEnable': (4, struct.pack('<I', 1)),
        'ForceSeamlessBootTransition': (4, struct.pack('<I', 1)),
        'DisableDCVS': (4, struct.pack('<I', 1)),
        'DisableVideo': (4, struct.pack('<I', 1)),
        'PreventPowerCollapse': (4, struct.pack('<I', 1)),
        'ForceActive': (4, struct.pack('<I', 1)),
        'DDRHighestBankBit': (4, struct.pack('<I', 15)),
    }

    node = find_node(r"QCOM\Drivers\DxKMD")
    if node:
        vals = {}
        for v in h.node_values(node):
            k = h.value_key(v)
            t, val = h.value_value(v)
            vals[k] = {'key': k, 't': t, 'value': val}
        for k, (t, val) in target_values.items():
            vals[k] = {'key': k, 't': t, 'value': val}
        h.node_set_values(node, list(vals.values()))
        print("Patched QCOM\\Drivers\\DxKMD successfully!")

    h.commit(soft_path)
    print("SOFTWARE hive committed successfully!")

if __name__ == '__main__':
    patch_system()
    patch_software()
