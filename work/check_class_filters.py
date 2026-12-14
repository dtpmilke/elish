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

class_node = find_node(r"ControlSet001\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}")
for v in h.node_values(class_node):
    print(h.value_key(v))
