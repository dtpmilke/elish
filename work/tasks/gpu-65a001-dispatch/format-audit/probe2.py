# -*- coding: utf-8 -*-
# format-audit probe 2: p1 arrays with count=[entry+4], stride 0x18; p2 pair lists.
import struct, json, hashlib

SYS = r"C:\elish-pc\work\dev\signed\qcdxkm8250-s4a-p1c.sys"
d = open(SYS, "rb").read()
pe = struct.unpack_from("<I", d, 0x3c)[0]
nsec = struct.unpack_from("<H", d, pe + 6)[0]
optsz = struct.unpack_from("<H", d, pe + 20)[0]
base = struct.unpack_from("<Q", d, pe + 24 + 24)[0]
secs = []
so = pe + 24 + optsz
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

STRIDE = 0x18
cases = [("A13", 0x1bbe88, 12), ("B13", 0x1bbe98, 12), ("A14", 0x1bbe88, 13), ("B14", 0x1bbe98, 13)]
out = {}
for nm, drva, idx in cases:
    tbl = u64(drva, 8) - base
    e = tbl + idx * 0x20
    key = u32(e, 0); cnt = u32(e, 4); p1 = u64(e, 8); f16 = u32(e, 0x10); f20 = u32(e, 0x14); p2 = u64(e, 0x18)
    print(f"== {nm}: table={tbl:#x} idx={idx} key={key} count[+4]={cnt} p1={p1:#x} [+0x10]={f16:#x} [+0x14]={f20:#x} p2={p2:#x}")
    elems = []
    for i in range(cnt):
        er = p1 - base + i * STRIDE
        raw = rd(er, STRIDE)
        sel, b0, a, b, c, fl = struct.unpack("<IIIIII", raw)
        elems.append({"i": i, "rva": hex(er), "raw": raw.hex(), "sel": hex(sel), "sel_dec": sel,
                      "u4": hex(b0), "a": hex(a), "b": hex(b), "c": hex(c), "flag": hex(fl)})
        print(f"  [{i}] @{er:#x} {raw.hex()}  sel={sel:#010x} +4={b0:#x} a={a:#x} b={b:#x} c={c:#x} flag={fl:#x}")
    # p2 pairs
    lo_rva = p2 - base
    pairs = []
    off = 0
    while off < 0x4000:
        lo_v, hi_v = struct.unpack("<II", rd(lo_rva + off, 8))
        if lo_v == 0xffff and hi_v == 0xffff:
            break
        pairs.append({"lo": lo_v, "hi": hi_v}); off += 8
    print(f"  p2 @{lo_rva:#x}: pairs={len(pairs)} terminator_off={off:#x} [+0x10]={f16}")
    print("   ranges:", [(hex(p['lo']), hex(p['hi'])) for p in pairs])
    out[nm] = {"key": key, "table": hex(tbl), "idx": idx, "count4": cnt, "f10": f16, "p1": hex(p1), "p2": hex(p2),
               "elems": elems, "p2_pairs": pairs, "p2_count": len(pairs)}

json.dump(out, open(r"C:\elish-pc\work\tasks\gpu-65a001-dispatch\format-audit\evidence.json", "w"), indent=1)
print("written evidence.json")
