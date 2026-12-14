import hivex

h = hivex.Hivex('/mnt/c/elish-pc/work/live_hives/SOFTWARE')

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

tree = find_node(r"Microsoft\Windows NT\CurrentVersion\Schedule\TaskCache\Tree")
if tree:
    print("Listing tasks in Tree root and subkeys:")
    def list_tree(node, prefix=""):
        for c in h.node_children(node):
            name = h.node_name(c)
            full = f"{prefix}\\{name}" if prefix else name
            if any(term in full.lower() for term in ['elish', 'wd', 'wifi', 'bisect', 'audgo', 'ipcc', 'aebreset']):
                print("FOUND TASK IN CACHE:", full)
            list_tree(c, full)
    list_tree(tree)
print("Task scan done.")
