#!/usr/bin/env python3
"""parse-qcr-ret.py <kd.log> [--expect-children N] - decode [QCR-RET] dumps and [ENUM-RET] counters from a saved kd log.
Read-only. Record = 7 dwords (0x1c): type, tech, cap2, cap3, hpd, acpiuid, childuid.
Expected before the change: 3 records (display uid0, display uid1, Other 0x8000), ENUM-RET children=3 sources=2.
Expected after DisableExternal=4: 2 records (display uid0, Other 0x8000), ENUM-RET children=2 sources=1.
Exit 1 if --expect-children is given and the last QCR-RET dump disagrees."""
import re
import sys

log = open(sys.argv[1], encoding="utf-8", errors="replace").read().replace("\r", "")
exp = None
if "--expect-children" in sys.argv:
    exp = int(sys.argv[sys.argv.index("--expect-children") + 1])
TYPES = {1: "VideoOutput", 2: "Other", 3: "IntegratedDisplay"}
TECH = {0x80000000: "INTERNAL", 5: "HDMI", 0xA: "DP_EXTERNAL", 0: "-"}
lines = log.split("\n")
last_children = None
dump_no = 0
for i, ln in enumerate(lines):
    if "[QCR-RET]" in ln and not ln.lstrip().startswith(">>>") and "bp" not in ln:
        words = []
        for l2 in lines[i + 1:i + 14]:
            m = re.match(r"\s*(?:[0-9a-f]{8}`[0-9a-f]{8}\s+)((?:[0-9a-f]{8}\s*)+)$", l2.strip())
            if m:
                words += [int(w, 16) for w in m.group(1).split()]
            elif words:
                break
        recs = []
        for k in range(0, len(words) - 6, 7):
            r = words[k:k + 7]
            if r[0] == 0:
                break
            recs.append(r)
        dump_no += 1
        print("QCR-RET #%d (line %d): %d record(s)" % (dump_no, i + 1, len(recs)))
        for r in recs:
            print("  type=%s tech=%s hpd=%d acpiuid=0x%x childuid=0x%x" % (
                TYPES.get(r[0], r[0]), TECH.get(r[1], hex(r[1])), r[4], r[5], r[6]))
        last_children = len(recs)
    if "[ENUM-RET]" in ln and not ln.lstrip().startswith(">>>") and "bp" not in ln:
        for l2 in lines[i + 1:i + 5]:
            m = re.match(r"\s*(?:[0-9a-f]{8}`[0-9a-f]{8}\s+)([0-9a-f]{8})\s+([0-9a-f]{8})", l2.strip())
            if m:
                print("ENUM-RET (line %d): children=%d sources=%d" % (i + 1, int(m.group(1), 16), int(m.group(2), 16)))
                break
if dump_no == 0:
    print("no [QCR-RET] dump found")
if exp is not None and last_children != exp:
    print("MISMATCH: expected %d children, got %s" % (exp, last_children))
    sys.exit(1)
