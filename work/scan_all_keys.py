import hivex

for hive_name in ['SYSTEM', 'SOFTWARE']:
    h = hivex.Hivex(f'/mnt/c/elish-pc/work/live_hives/{hive_name}')
    print(f"\n================ SCANNING {hive_name} ================")
    
    def scan_node(node, path):
        for v in h.node_values(node):
            k = h.value_key(v)
            if any(term in k.lower() for term in ['ubwc', 'seamless', 'dcvs', 'powercollapse']):
                t, val = h.value_value(v)
                print(f"[{path}] {k} (type {t}): {val.hex()}")
        for child in h.node_children(node):
            cname = h.node_name(child)
            scan_node(child, f"{path}\\{cname}")
            
    scan_node(h.root(), "")
