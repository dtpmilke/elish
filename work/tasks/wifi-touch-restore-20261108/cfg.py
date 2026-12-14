import hivex, sys
h = hivex.Hivex(sys.argv[1], write=False)
root = h.node_get_child(h.root(), "ControlSet001")
enum = h.node_get_child(root, "Enum")
def walk(node, path, depth=0):
    if depth > 2: return
    for ch in h.node_children(node) or []:
        name = h.node_name(ch)
        p = path + "\\" + name
        vals = {h.value_key(v): h.value_value(v)[1] for v in h.node_values(ch)}
        if "ConfigFlags" in vals:
            cf = int.from_bytes(vals["ConfigFlags"][:4], "little")
            svc = vals.get("Service", b"\0\0").decode("utf-16le", "replace").rstrip("\x00") or "-"
            desc = vals.get("DeviceDesc", b"\0\0").decode("utf-16le", "replace").rstrip("\x00")[:34]
            print(f"{cf:>3}  {svc:<14} {p[:70]:<70} {desc}")
        walk(ch, p, depth+1)
for top in ("ROOT",):
    n = h.node_get_child(enum, top)
    if n: walk(n, "Enum\\"+top)
