#!/usr/bin/env python3
"""static-check.py <qcdx.sys> - offline re-check of the 'phantom second display' chain (read-only).
Usage: python C:/elish-pc/work/tasks/onedisplay-20261116/static-check.py C:/elish-pc/work/dev/p1r/qcdxkm8250-s4a-p1r.unsigned.sys
Facts checked (RVA = VA - 0x140000000), see PLAN.md section 1:
  - platform descriptor MDP 6.2 (SM8250) at RVA 0x1b5d00: count@+0x18, list@+0x20; list entries {type, flags, n}
    (flags bit16 = panel-class entry, bit17 = the entry that DisableExternal can drop; type 6 = virtual/WB per RESULT-E1aw.md:382)
  - filter function 0xd6650 (type -> DisableExternal bit): types 4,5,6,8,9,10 -> bits 0..5
  - p1m QCR cave (PAGE 0x355740/0x355760) present
Nothing is written. Exit code 1 if an expectation fails."""
import struct
import sys

p = sys.argv[1]
d = open(p, "rb").read()
pe = struct.unpack_from("<I", d, 0x3C)[0]
nsec = struct.unpack_from("<H", d, pe + 6)[0]
optsz = struct.unpack_from("<H", d, pe + 20)[0]
base = struct.unpack_from("<Q", d, pe + 24 + 24)[0]
secs = []
for i in range(nsec):
    o = pe + 24 + optsz + 40 * i
    name = d[o:o + 8].rstrip(b"\0").decode()
    vs, va, rs, ro = struct.unpack_from("<IIII", d, o + 8)
    secs.append((name, va, vs, rs, ro))


def off(rva):
    for name, va, vs, rs, ro in secs:
        if va <= rva < va + min(vs, rs):
            return ro + rva - va
    raise ValueError(hex(rva))


def u32(rva):
    return struct.unpack_from("<I", d, off(rva))[0]


def u64(rva):
    return struct.unpack_from("<Q", d, off(rva))[0]


bad = 0


def check(label, ok, info=""):
    global bad
    print(("PASS " if ok else "FAIL ") + label + (" " + info if info else ""))
    if not ok:
        bad += 1


# 1. platform descriptor selected for family 6 / version 2 (MDP 6.2)
t_fam = u64(0x1918A0 + 6 * 8) - base
ent = u32(t_fam + 2 * 16)
desc = u64(t_fam + 2 * 16 + 8) - base
check("family6->0x%x entry[2] id=0x%x desc=0x%x" % (t_fam, ent, desc), desc == 0x1B5D00)
cnt = u32(desc + 0x18)
lst = u64(desc + 0x20) - base
check("descriptor count@+0x18 = %d (file off 0x%x)" % (cnt, off(desc + 0x18)), cnt == 2)
for i in range(cnt):
    t, fl, n = u32(lst + 12 * i), u32(lst + 12 * i + 4), u32(lst + 12 * i + 8)
    kind = "internal(bit16)" if fl & 0x10000 else ("bit17-entry (virtual/WB per E1aw:382)" if fl & 0x20000 else "other")
    print("  entry %d: type=%d flags=0x%08x n=%d -> %s" % (i, t, fl, n, kind))
check("entry0 type1 (bit16), entry1 type6 (bit17)", u32(lst) == 1 and u32(lst + 4) & 0x10000 and u32(lst + 12) == 6 and u32(lst + 16) & 0x20000)

# 2. DisableExternal filter 0xd6650: type -> bit
exp = {0xD6650: 0x7100101F, 0xD6660: 0x7100141F, 0xD6670: 0x7100181F, 0xD6678: 0x53020820,
       0xD6680: 0x7100201F, 0xD6690: 0x7100241F, 0xD66A0: 0x7100281F, 0xD66A4: 0x53051420}
ok = all(u32(a) == w for a, w in exp.items())
check("filter 0xd6650: cmp #4/5/6/8/9/10 -> ubfx bit0..5 (type6 -> bit2 -> value 4)", ok)

# 3. QCR cave of p1m
cave = [u32(0x355740), u32(0x355760)]
check("QCR cave @0x355740/0x355760 (child0 -> type1/tech5)", cave == [0x350000B7, 0x35000057], "words " + " ".join("%08x" % c for c in cave))

# 4. proposed driver patch (option 3): descriptor count 2 -> 1
print("option-3 patch: file offset 0x%x, dword %d -> 1" % (off(desc + 0x18), cnt))
sys.exit(1 if bad else 0)
