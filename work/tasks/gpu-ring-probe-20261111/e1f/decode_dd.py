#!/usr/bin/env python3
"""decode_dd.py <ringdump.txt> <base_hex> - parse kd `dd` text of the three qcdx log rings
(sections [R0]/[R1]/[R2]) and print records sorted by global seq.
Record 0x28: ts u64, seq, ret32, a1..a5, id. Read-only on inputs."""
import re
import struct
import sys

txt = open(sys.argv[1], encoding="utf-8", errors="replace").read()
base = int(sys.argv[2], 16)
recs = []
for lvl in (0, 1, 2):
    m = re.search(r"kd> \[R%d\]\n(.*?)\n\[R%d-END\]" % (lvl, lvl), txt, re.S)
    if not m:
        print("no section R%d" % lvl)
        continue
    words = []
    for line in m.group(1).splitlines():
        mm = re.match(r"\s*[0-9a-f]{8}`[0-9a-f]{8}\s+((?:[0-9a-f]{8}\s*)+)$", line.strip())
        if mm:
            words += [int(w, 16) for w in mm.group(1).split()]
    data = struct.pack("<%dI" % len(words), *words)
    for i in range(len(data) // 0x28):
        ts, seq, ret, a1, a2, a3, a4, a5, lid = struct.unpack_from("<QIIIIIIII", data, i * 0x28)
        if ts == 0 and seq == 0 and ret == 0:
            continue
        recs.append((seq, lvl, i, ts, (ret - base) & 0xFFFFFFFF, lid, (a1, a2, a3, a4, a5)))
    print("R%d: %d bytes" % (lvl, len(data)))
recs.sort()
for seq, lvl, i, ts, rva, lid, a in recs:
    print("seq=%d L%d slot=%d ts=%x callerRVA=%x ID=%x args=%s" % (seq, lvl, i, ts, rva, lid, " ".join("%x" % x for x in a)))
