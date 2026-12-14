#!/usr/bin/env python3
"""callee_fix.py - coordinator addendum to logid-map.tsv (read-only on inputs).

For DDI logger sites whose status was classified 'other' because w19 passes
through csel, walk back to the nearest 'mov w19, w0' and report the bl/blr
immediately before it. Output: ddi-callee.tsv (ret_rva, log_id, callee_site, callee).
"""
import csv
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
DIS = os.path.join(os.path.dirname(os.path.dirname(HERE)),
                   "gpu-invalidparam-20261111", "trace", "full.disasm.txt")
LO, HI = 0x1402934B0, 0x140294858

ins = []
pat = re.compile(r"^([0-9a-f]{9}):\s+[0-9a-f]{8}\s+(.*)$")
with open(DIS, encoding="utf-8", errors="replace") as f:
    for line in f:
        m = pat.match(line)
        if not m:
            continue
        a = int(m.group(1), 16)
        if a < LO:
            continue
        if a > HI:
            break
        ins.append((a, m.group(2).strip()))
idx = {a: i for i, (a, _) in enumerate(ins)}

rows = list(csv.DictReader(open(os.path.join(HERE, "logid-map.tsv"), encoding="utf-8"), delimiter="\t"))
out = []
for r in rows:
    if r["func"] != "DDI":
        continue
    site = 0x140000000 + int(r["site_rva"], 16)
    i = idx[site]
    callee_site = callee = ""
    for j in range(i - 1, max(i - 24, 0), -1):
        t = ins[j][1]
        if re.match(r"mov\s+w19, w0\b", t):
            pa, pt = ins[j - 1]
            if pt.startswith("bl"):
                callee_site = "%x" % (pa - 0x140000000)
                callee = pt.split("<")[0].split()[-1] if pt.startswith("bl\t") or pt.startswith("bl ") else "blr"
            break
        if re.match(r"(ldr|mov)\s+w19,", t):
            break
        if t.startswith("b\t") or t == "ret":
            break
    out.append((r["ret_rva"], r["log_id"], r["wrapper"], callee_site, callee, r["status_value"]))

with open(os.path.join(HERE, "ddi-callee.tsv"), "w", encoding="utf-8", newline="") as f:
    f.write("ret_rva\tlog_id\twrapper\tcallee_site\tcallee\tstatus_const\n")
    for o in out:
        f.write("\t".join(o) + "\n")
n = sum(1 for o in out if o[4])
print("DDI sites: %d, with callee via mov w19,w0: %d" % (len(out), n))
for o in out:
    if o[4]:
        print(o[0], o[1], o[3], o[4])
