#!/usr/bin/env python3
"""ЧЕРНОВИК 2026-11-16, НЕ ПРОВЕРЕНО НА УСТРОЙСТВЕ. Офлайн-спасение: Services\\QCDX\\Start -> 4 в КОПИИ куста SYSTEM.
Модель: work/tasks/wifi-touch-restore-20261108/fix-cfg.py (hivex). ControlSet берётся из Select\\Current (не зашит 001).
usage: fix-start4.py <hive-copy(rw)> [--apply]
Конвейер (запись раздела Windows - ТОЛЬКО по явному допуску): pull-fresh.sh (ro) -> fix-start4.py --apply на копии -> push по образцу push-fix4.sh
(EXPECT=sha256 копии, rw-монтирование, при отказе fsck.ntfs -d, бэкап SYSTEM+LOG1+LOG2, подмена, rm LOG1/LOG2, read-back ro). Потеря LOG1/LOG2 = потеря записей реестра, не дошедших до основного куста.
"""
import sys

import hivex

HIVE = sys.argv[1]
APPLY = "--apply" in sys.argv

h = hivex.Hivex(HIVE, write=APPLY)
root = h.root()


def child(n, name):
    c = h.node_get_child(n, name) if n is not None else None
    if c is None:
        print("MISSING", name)
    return c


sel = child(root, "Select")
cur = None
for v in h.node_values(sel):
    if h.value_key(v) == "Current":
        cur = int.from_bytes(h.value_value(v)[1], "little")
print("Select\\Current =", cur)
if cur is None:
    sys.exit(2)
node = child(child(child(root, "ControlSet%03d" % cur), "Services"), "QCDX")
if node is None:
    sys.exit(2)
old = None
for v in h.node_values(node):
    k = h.value_key(v)
    if k in ("Start", "StartOverride"):
        val = int.from_bytes(h.value_value(v)[1], "little")
        print("  %s = %d" % (k, val))
        if k == "Start":
            old = val
print("Start: %s -> 4" % old)
if APPLY:
    h.node_set_value(node, {"key": "Start", "t": 4, "value": (4).to_bytes(4, "little")})
    h.commit(None)
    chk = hivex.Hivex(HIVE, write=False)
    n2 = chk.node_get_child(chk.node_get_child(chk.node_get_child(chk.root(), "ControlSet%03d" % cur), "Services"), "QCDX")
    for v in chk.node_values(n2):
        if chk.value_key(v) == "Start":
            print("VERIFY Start =", int.from_bytes(chk.value_value(v)[1], "little"))
