import hivex
import struct
import shutil
import os

def patch_system():
    src = '/mnt/c/elish-pc/work/live_hives/SYSTEM_current'
    dst = '/mnt/c/elish-pc/work/live_hives/SYSTEM_patched'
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

    # 1. Remove DisableVideo in 0002 and 0003
    for subkey in ['0002', '0003']:
        node = find_node(rf"ControlSet001\Control\Class\{{4d36e968-e325-11ce-bfc1-08002be10318}}\{subkey}")
        if node:
            vals = {}
            for v in h.node_values(node):
                k = h.value_key(v)
                t, val = h.value_value(v)
                if k.lower() != 'disablevideo':
                    vals[k] = {'key': k, 't': t, 'value': val}
            h.node_set_values(node, list(vals.values()))
            print(f"Removed DisableVideo from node {subkey}")

    # 2. Set QCDX Start = 4 (Disabled for safe initial boot)
    qcdx = find_node(r"ControlSet001\Services\QCDX")
    if qcdx:
        vals = {}
        for v in h.node_values(qcdx):
            k = h.value_key(v)
            t, val = h.value_value(v)
            vals[k] = {'key': k, 't': t, 'value': val}
        vals['Start'] = {'key': 'Start', 't': 4, 'value': struct.pack('<I', 4)}
        h.node_set_values(qcdx, list(vals.values()))
        print("Set QCDX Start = 4 (safe mode / BasicDisplay)")

    # 3. Set elishnt Start = 4 (disable parasitic 157MB logger)
    elishnt = find_node(r"ControlSet001\Services\elishnt")
    if elishnt:
        vals = {}
        for v in h.node_values(elishnt):
            k = h.value_key(v)
            t, val = h.value_value(v)
            vals[k] = {'key': k, 't': t, 'value': val}
        vals['Start'] = {'key': 'Start', 't': 4, 'value': struct.pack('<I', 4)}
        h.node_set_values(elishnt, list(vals.values()))
        print("Set elishnt Start = 4 (disabled)")

    h.commit(dst)
    print("SYSTEM hive patched successfully!")

def patch_software():
    src = '/mnt/c/elish-pc/work/SOFTWARE_clean'
    dst = '/mnt/c/elish-pc/work/live_hives/SOFTWARE_patched'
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

    node = find_node(r"QCOM\Drivers\DxKMD")
    if node:
        vals = {}
        for v in h.node_values(node):
            k = h.value_key(v)
            t, val = h.value_value(v)
            if k.lower() != 'disablevideo':
                vals[k] = {'key': k, 't': t, 'value': val}
        h.node_set_values(node, list(vals.values()))
        print("Removed DisableVideo from QCOM\\Drivers\\DxKMD")

    h.commit(dst)
    print("SOFTWARE hive patched successfully!")

if __name__ == '__main__':
    patch_system()
    patch_software()
