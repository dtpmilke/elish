import hivex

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

tree_node = find_node(r"Microsoft\Windows NT\CurrentVersion\Schedule\TaskCache\Tree")
if tree_node:
    print("Tasks in TaskCache\\Tree:")
    for c in h.node_children(tree_node):
        print(" -", h.node_name(c))
else:
    print("Tree node not found")
