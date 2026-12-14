#!/usr/bin/env python3
"""Read-only: list every service in a SYSTEM hive that has a StartOverride key,
with StartOverride value '0' and the base Start value."""
import sys
import hivex

path = sys.argv[1]
h = hivex.Hivex(path, write=False)
root = h.root()
CS = h.node_get_child(root, "ControlSet001") or h.node_get_child(root, "CurrentControlSet")


def child(node, name):
    try:
        return h.node_get_child(node, name)
    except Exception:
        return None


def val(node, name):
    for v in h.node_values(node):
        if h.value_key(v) == name:
            return h.value_value(v)[1]
    return None


def dword(b):
    if b is None:
        return None
    return int.from_bytes(b[:4], "little") if len(b) >= 4 else b


svc = child(CS, "Services")
print(f"# services scanned under {h.node_name(CS)}")
rows = []
for s in h.node_children(svc):
    name = h.node_name(s)
    so = child(s, "StartOverride")
    if so is None:
        continue
    rows.append((name, dword(val(so, "0")), dword(val(s, "Start")), [h.node_name(c) for c in h.node_children(so)]))
for name, sov, start, kids in sorted(rows):
    print(f"{name}\tSO0={sov}\tStart={start}\tvalues={kids}")
print(f"# total with StartOverride: {len(rows)}")
