import hivex

h = hivex.Hivex('/mnt/c/elish-pc/work/live_hives/BCD')
root = h.root()
objects = None
for child in h.node_children(root):
    if h.node_name(child).lower() == 'objects':
        objects = child
        break

if objects:
    for obj in h.node_children(objects):
        obj_name = h.node_name(obj)
        elements = None
        for c in h.node_children(obj):
            if h.node_name(c).lower() == 'elements':
                elements = c
                break
        if elements:
            for el in h.node_children(elements):
                el_name = h.node_name(el)
                if '25000080' in el_name.lower():
                    print(f"Object {obj_name} has safeboot element: {el_name}")
print("BCD scan complete.")
