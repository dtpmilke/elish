import hivex

h = hivex.Hivex('/mnt/c/elish-pc/work/live_hives/SOFTWARE_device')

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

def dump_node(path):
    node = find_node(path)
    print(f"\n=== NODE: {path} ===")
    if not node:
        print("  [NOT FOUND]")
        return
    for v in h.node_values(node):
        k = h.value_key(v)
        t, val = h.value_value(v)
        try:
            s = val.decode('utf-16le').strip('\x00')
            print(f"  {k} = '{s}'")
        except:
            print(f"  {k} = {val}")

tree_node = find_node(r"Microsoft\Windows NT\CurrentVersion\Schedule\TaskCache\Tree")
if tree_node:
    print("Tasks in TaskCache\\Tree:")
    for c in h.node_children(tree_node):
        print(" -", h.node_name(c))
else:
    print("Tree node not found")

dump_node(r"Microsoft\Windows\CurrentVersion\Run")
dump_node(r"Microsoft\Windows\CurrentVersion\RunOnce")
dump_node(r"Microsoft\Windows NT\CurrentVersion\Winlogon")
dump_node(r"QCOM\Drivers\DxKMD")
