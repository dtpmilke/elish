import hivex
import struct

def verify_system():
    h = hivex.Hivex('/mnt/c/elish-pc/work/live_hives/SYSTEM')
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

    print("=== VERIFYING SYSTEM ===")
    for subkey in ['0002', '0003']:
        node = find_node(rf"ControlSet001\Control\Class\{{4d36e968-e325-11ce-bfc1-08002be10318}}\{subkey}")
        print(f"Node {subkey}:")
        for v in h.node_values(node):
            k = h.value_key(v)
            if k in ['UBWCEnable', 'ForceSeamlessBootTransition', 'DisableDCVS', 'DisableVideo', 'PreventPowerCollapse', 'ForceActive', 'DDRHighestBankBit']:
                t, val = h.value_value(v)
                print(f"  {k} = {struct.unpack('<I', val)[0]}")

    elishgpu = find_node(r"ControlSet001\Services\elishgpu")
    for v in h.node_values(elishgpu):
        if h.value_key(v) == 'Start':
            print("elishgpu Start =", struct.unpack('<I', h.value_value(v)[1])[0])

def verify_software():
    h = hivex.Hivex('/mnt/c/elish-pc/work/live_hives/SOFTWARE')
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

    print("\n=== VERIFYING SOFTWARE ===")
    node = find_node(r"QCOM\Drivers\DxKMD")
    for v in h.node_values(node):
        k = h.value_key(v)
        if k in ['UBWCEnable', 'ForceSeamlessBootTransition', 'DisableDCVS', 'DisableVideo', 'PreventPowerCollapse', 'ForceActive', 'DDRHighestBankBit']:
            t, val = h.value_value(v)
            print(f"  {k} = {struct.unpack('<I', val)[0]}")

if __name__ == '__main__':
    verify_system()
    verify_software()
