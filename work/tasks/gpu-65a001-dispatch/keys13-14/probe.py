# -*- coding: utf-8 -*-
# keys13/14 probe: p2 (.rdata range-lists) и элементы p1 (stride 0x18) по коду reader 0x2adc3c..0x2adebc
import struct, json

SYS = r"C:\elish-pc\work\dev\signed\qcdxkm8250-s4a-p1c.sys"
IMG = 0x140000000
d = open(SYS, "rb").read()

# PE sections
pe = struct.unpack("<I", d[0x3c:0x40])[0]
nsec = struct.unpack("<H", d[pe+6:pe+8])[0]
optsz = struct.unpack("<H", d[pe+20:pe+22])[0]
sec = pe + 24 + optsz
secs = []
for i in range(nsec):
    s = d[sec+i*40: sec+(i+1)*40]
    name = s[0:8].rstrip(b"\0").decode("ascii", "replace")
    vsize, va, rsize, rptr = struct.unpack("<IIII", s[8:24])
    secs.append((name, va, vsize, rptr, rsize))
print("sections:", [(n, hex(v), hex(vs), hex(rp)) for n, v, vs, rp, rs in secs])

def off_of(rva):
    for n, va, vs, rp, rs in secs:
        if va <= rva < va + vs:
            return rp + (rva - va)
    raise ValueError(hex(rva))

def rd(rva, n):
    o = off_of(rva)
    return d[o:o+n]

def u32(rva): return struct.unpack("<I", rd(rva, 4))[0]
def u64(rva): return struct.unpack("<Q", rd(rva, 8))[0]

out = {"sections": [(n, hex(v), hex(vs)) for n, v, vs, rp, rs in secs]}

# --- p2: список пар u32 {lo, hi}, стоп пара {0xffff,0xffff}; проверка [x20+0x48] в [lo,hi) ---
def range_list(rva):
    res = []
    for i in range(64):
        lo = u32(rva + i*8); hi = u32(rva + i*8 + 4)
        res.append((lo, hi))
        if lo == 0xffff and hi == 0xffff:
            break
    return res

for name, rva in (("A13", 0x14d7a8), ("B13", 0x14d728), ("A14", 0x14d748), ("B14", 0x14d738)):
    rl = range_list(rva)
    out["p2_" + name] = [f"{lo:#x}..{hi:#x}" for lo, hi in rl]
    print(f"p2 {name} @{rva:#x}: " + " ".join(f"[{lo:#x},{hi:#x})" for lo, hi in rl))
    # окрестность: строки поблизости?
    raw = rd(rva, 0x60)
    print("  hex:", raw.hex())

# --- p1: элементы 0x18 байт: [0]=selector(==[x20+0x48] или -1 wildcard), [0x14]=flag(1=стоп/особый), остальное - payload ---
def elems(rva, cnt):
    res = []
    for i in range(cnt):
        e = rd(rva + i*0x18, 0x18)
        res.append(struct.unpack("<6I", e))
    return res

for name, rva, cnt in (("A13", 0x1b15e0, 0x86), ("B13", 0x1b0600, 0x4e), ("A14", 0x1b0ba0, 3), ("B14", 0x1b1910, 4)):
    es = elems(rva, cnt)
    sels = [e[0] for e in es]
    wild = sum(1 for s in sels if s == 0xffffffff)
    flags = sorted({e[5] for e in es})
    out["p1_" + name] = {"rva": hex(rva), "count": cnt,
                         "selectors": [hex(s) for s in sels],
                         "wildcards": wild, "flags_seen": [hex(f) for f in flags],
                         "first_elems": [[hex(x) for x in e] for e in es[:6]]}
    print(f"p1 {name} @{rva:#x} cnt={cnt:#x} wildcards={wild} flags={[hex(f) for f in flags]}")
    print("  sels:", " ".join(f"{s:#x}" for s in sels[:40]), "..." if cnt > 40 else "")
    for e in es[:4]:
        print("   ", " ".join(f"{x:08x}" for x in e))

json.dump(out, open(r"C:\elish-pc\work\tasks\gpu-65a001-dispatch\keys13-14\evidence.json", "w"), indent=1)
print("OK")
