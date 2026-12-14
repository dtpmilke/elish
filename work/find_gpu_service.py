import hivex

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

services = find_node(r"ControlSet001\Services")
if services:
    for c in h.node_children(services):
        name = h.node_name(c)
        if 'dx' in name.lower() or 'adreno' in name.lower() or 'gpu' in name.lower() or 'qcd' in name.lower():
            print(f"Service: {name}")
