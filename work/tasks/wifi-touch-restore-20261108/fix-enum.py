#!/usr/bin/env python3
"""Restore the driver-binding values of two Enum nodes from a known-good SYSTEM hive.

usage: fix-enum.py <bak-hive(ro)> <fix-hive(rw)> [--apply]
Without --apply it only prints what would change.
"""
import sys

import hivex

BAK, FIX = sys.argv[1], sys.argv[2]
APPLY = "--apply" in sys.argv

TARGETS = [
    r"ControlSet001\Enum\ROOT\NVTBB\0000",
    r"ControlSet001\Enum\PCI\VEN_17CB&DEV_1101&SUBSYS_010817CB&REV_01\4&354dc085&0&0000",
]
FORCE_REINSTALL = [
    r"ControlSet001\Enum\ROOT\NVTBB\0000",
    r"ControlSet001\Enum\PCI\VEN_17CB&DEV_1101&SUBSYS_010817CB&REV_01\4&354dc085&0&0000",
]


TYPE_MAP = {
    "none": 0,
    "string": getattr(hivex, "REG_SZ", 1),
    "expandstring": getattr(hivex, "REG_EXPAND_SZ", 2),
    "binary": getattr(hivex, "REG_BINARY", 3),
    "dword": getattr(hivex, "REG_DWORD", 4),
    "dword_be": getattr(hivex, "REG_DWORD_BIG_ENDIAN", 5),
    "link": getattr(hivex, "REG_LINK", 6),
    "multi_string": getattr(hivex, "REG_MULTI_SZ", 7),
    "resource_list": getattr(hivex, "REG_RESOURCE_LIST", 8),
    "full_resource_descriptor": getattr(hivex, "REG_FULL_RESOURCE_DESCRIPTOR", 9),
    "qword": getattr(hivex, "REG_QWORD", 11),
}


def tcode(t):
    if isinstance(t, int):
        return t
    return TYPE_MAP.get(str(t), 3)


def node(h, path, create=False):
    cur = h.root()
    for part in path.split("\\"):
        nxt = h.node_get_child(cur, part)
        if nxt is None:
            if not create:
                return None
            nxt = h.node_add_child(cur, part)
        cur = nxt
    return cur


def values(h, n):
    out = {}
    for v in h.node_values(n):
        tv = h.value_type(v)
        vv = h.value_value(v)
        t = tv[0] if isinstance(tv, tuple) else tv
        data = vv[1] if isinstance(vv, tuple) else vv
        out[h.value_key(v)] = (t, data)
    return out


bak = hivex.Hivex(BAK, write=False)
fix = hivex.Hivex(FIX, write=APPLY)

for path in TARGETS:
    nb, nf = node(bak, path), node(fix, path, create=APPLY)
    print(f"### {path}")
    if nb is None:
        print("  !! not in backup"); continue
    if nf is None:
        print("  !! not in target"); continue
    vb, vf = values(bak, nb), values(fix, nf)
    print("  bak  :", ", ".join(sorted(vb)))
    print("  fix  :", ", ".join(sorted(vf)))
    add = [k for k in vb if k not in vf]
    chg = [k for k in vb if k in vf and vf[k] != vb[k]]
    print("  add  :", add or "-")
    print("  diff :", [k for k in chg] or "-")
    if not APPLY:
        continue
    for k in sorted(vb):
        t, data = vb[k]
        if k in vf and vf[k][1] == data:
            continue
        fix.node_set_value(nf, {"key": k, "t": tcode(t), "value": data})
    print("  wrote", len(vb), "values from backup")

for path in FORCE_REINSTALL:
    nf = node(fix, path)
    if nf is None or not APPLY:
        continue
    fix.node_set_value(nf, {"key": "ConfigFlags", "t": tcode("dword"), "value": (1).to_bytes(4, "little")})
    print(f"  ConfigFlags=1 -> {path}")

if APPLY:
    fix.commit(None)
    print("committed")

# verify
if APPLY:
    chk = hivex.Hivex(FIX, write=False)
    for path in TARGETS:
        n = node(chk, path)
        if n is None:
            print("VERIFY", path, "MISSING"); continue
        v = values(chk, n)
        print("VERIFY", path.split('\\')[-2][:28], "Service=", v.get("Service", ("", b"-"))[1].decode("utf-16le", "replace").rstrip("\x00"),
              "Driver=", v.get("Driver", ("", b"-"))[1].decode("utf-16le", "replace").rstrip("\x00"),
              "ConfigFlags=", int.from_bytes(v.get("ConfigFlags", (0, b"\0\0\0\0"))[1], "little"))
