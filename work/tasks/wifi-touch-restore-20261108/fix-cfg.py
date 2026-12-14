#!/usr/bin/env python3
"""Set ConfigFlags=0 (clear CONFIGFLAG_DISABLED) on the touch and WLAN devnodes.

usage: fix-cfg.py <hive-in(rw)> [--apply]
"""
import sys

import hivex

HIVE = sys.argv[1]
APPLY = "--apply" in sys.argv

NODES = [
    r"ControlSet001\Enum\ROOT\NVTBB\0000",
    r"ControlSet001\Enum\PCI\VEN_17CB&DEV_1101&SUBSYS_010817CB&REV_01\4&354dc085&0&0000",
]


def find(h, path):
    cur = h.root()
    for part in path.split("\\"):
        cur = h.node_get_child(cur, part)
        if cur is None:
            return None
    return cur


h = hivex.Hivex(HIVE, write=APPLY)
for path in NODES:
    n = find(h, path)
    if n is None:
        print("MISSING", path); continue
    cur = None
    for v in h.node_values(n):
        if h.value_key(v) == "ConfigFlags":
            cur = h.value_value(v)[1]
    now = int.from_bytes(cur, "little") if cur else None
    print(f"{path}\n   ConfigFlags: {now} -> 0")
    # keep the other bits, clear only bit0 (DISABLED)
    newval = (now or 0) & ~1
    print(f"   written: {newval}")
    if APPLY:
        h.node_set_value(n, {"key": "ConfigFlags", "t": 4, "value": newval.to_bytes(4, "little")})
if APPLY:
    h.commit(None)
    chk = hivex.Hivex(HIVE, write=False)
    for path in NODES:
        n = find(chk, path)
        for v in chk.node_values(n):
            if chk.value_key(v) == "ConfigFlags":
                print("VERIFY", path.split("\\")[3], int.from_bytes(chk.value_value(v)[1], "little"))
