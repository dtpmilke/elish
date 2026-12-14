# -*- coding: utf-8 -*-
# format-audit probe 3: [0x10] vs sum(hi-lo+1) over all 25 keys; p1 array tiling/overlap; callback switch table.
import struct, hashlib, json

SYS = r"C:\elish-pc\work\dev\signed\qcdxkm8250-s4a-p1c.sys"
d = open(SYS, "rb").read()
pe = struct.unpack_from("<I", d, 0x3c)[0]
nsec = struct.unpack_from("<H", d, pe + 6)[0]
optsz = struct.unpack_from("<H", d, pe + 20)[0]
base = struct.unpack_from("<Q", d, pe + 24 + 24)[0]
secs, so = [], pe + 24 + optsz
for i in range(nsec):
    name = d[so:so + 8].rstrip(b"\0").decode()
    vsz, va, rsz, ra = struct.unpack_from("<IIII", d, so + 8)
    secs.append((name, va, vsz, ra, rsz)); so += 40

def rva2off(rva):
    for name, va, vsz, ra, rsz in secs:
        if va <= rva < va + max(vsz, rsz):
            return rva - va + ra
    raise ValueError(hex(rva))

def rd(rva, n):
    o = rva2off(rva); return d[o:o + n]
def u32(rva, off=0): return struct.unpack("<I", rd(rva + off, 4))[0]
def u64(rva, off=0): return struct.unpack("<Q", rd(rva + off, 8))[0]
def s32(rva, off=0): return struct.unpack("<i", rd(rva + off, 4))[0]

res = {}
for nm, drva in (("A", 0x1bbe88), ("B", 0x1bbe98)):
    tbl = u64(drva, 8) - base
    rows, ok, tot = [], 0, 0
    spans = []
    for i in range(25):
        e = tbl + i * 0x20
        key, cnt, p1, f10, f14, p2 = u32(e, 0), u32(e, 4), u64(e, 8), u32(e, 0x10), u32(e, 0x14), u64(e, 0x18)
        lo_rva = p2 - base
        pairs, off = [], 0
        while off < 0x10000:
            lo, hi = struct.unpack("<II", rd(lo_rva + off, 8))
            if lo == 0xffff and hi == 0xffff:
                break
            pairs.append((lo, hi)); off += 8
        s = sum(hi - lo + 1 for lo, hi in pairs)
        agrees = (s == f10)
        ok += agrees
        spans.append((p1 - base, p1 - base + cnt * 0x18, key, i))
        rows.append({"i": i, "key": key, "count": cnt, "f10": f10, "sum_ranges": s,
                     "pairs": [(hex(a), hex(b)) for a, b in pairs], "agree": agrees,
                     "p1": hex(p1), "p2": hex(p2)})
        print(f"{nm} i={i:2d} key={key:2d} cnt={cnt:2d} [+0x10]={f10:#06x} sum(hi-lo+1)={s:4d} {'OK' if agrees else 'MISMATCH'} ranges={[(hex(a),hex(b)) for a,b in pairs]}")
    spans.sort()
    ov = [(hex(a[0]), hex(a[1]), a[2], hex(b[0]), b[2]) for a, b in zip(spans, spans[1:]) if b[0] < a[1]]
    print(f"{nm}: [+0x10]==sum(hi-lo+1): {ok}/25 ; p1 spans sorted, overlaps={len(ov)}", ov)
    res[nm] = {"agree": ok, "rows": rows, "overlaps": ov,
               "span_min": hex(spans[0][0]), "span_max": hex(spans[-1][1])}

# callback switch at 0x1e820: table 0x1f9b0 (s32 offsets, *4 from 0x1efd4)
print("== callback switch (0x1e820) targets ==")
tgt = {}
for k in range(0x22):
    off = s32(0x1f9b0 + 4 * k)
    a = 0x1efd4 + 4 * off
    tgt[k] = hex(a)
    if k in (0, 13, 14):
        print(f"  key={k} -> {a:#x}")
res["switch_targets"] = tgt
json.dump(res, open(r"C:\elish-pc\work\tasks\gpu-65a001-dispatch\format-audit\evidence2.json", "w"), indent=1)
print("written evidence2.json")
