# -*- coding: utf-8 -*-
# format-audit probe 1: PE sections, dispatch descriptors, entries idx12/13 raw bytes.
import struct, json, hashlib, os

SYS = r"C:\elish-pc\work\dev\signed\qcdxkm8250-s4a-p1c.sys"
d = open(SYS, "rb").read()
print("sha1", hashlib.sha1(d).hexdigest(), "size", hex(len(d)))

pe = struct.unpack_from("<I", d, 0x3c)[0]
nsec = struct.unpack_from("<H", d, pe + 6)[0]
optsz = struct.unpack_from("<H", d, pe + 20)[0]
base = struct.unpack_from("<Q", d, pe + 24 + 24)[0]
print("pe_off", hex(pe), "nsec", nsec, "imgbase", hex(base))
secs = []
so = pe + 24 + optsz
for i in range(nsec):
    name = d[so:so + 8].rstrip(b"\0").decode()
    vsz, va, rsz, ra = struct.unpack_from("<IIII", d, so + 8)
    secs.append((name, va, vsz, ra, rsz))
    print(f"{name:8s} va={va:#x} vsz={vsz:#x} raw={ra:#x} rsz={rsz:#x}")
    so += 40

def rva2off(rva):
    for name, va, vsz, ra, rsz in secs:
        if va <= rva < va + max(vsz, rsz):
            return rva - va + ra
    raise ValueError(hex(rva))

def rd(rva, n):
    o = rva2off(rva)
    return d[o:o + n]

def u32(rva, off=0): return struct.unpack("<I", rd(rva + off, 4))[0]
def u64(rva, off=0): return struct.unpack("<Q", rd(rva + off, 8))[0]

# descriptors
print("== descriptors ==")
for drva, nm in ((0x1bbe88, "A"), (0x1bbe98, "B")):
    raw = rd(drva, 0x10)
    print(nm, hex(drva), raw.hex(), "cnt=%d ptr=%#x" % (struct.unpack_from("<I", raw, 0)[0], struct.unpack_from("<Q", raw, 8)[0]))

for nm, drva in (("A", 0x1bbe88), ("B", 0x1bbe98)):
    cnt = u32(drva); ptr = u64(drva, 8)
    base_rva = ptr - base
    print(f"== {nm} table base={ptr:#x} rva={base_rva:#x} count={cnt} ==")
    for i in range(cnt):
        e = rd(base_rva + i * 0x20, 0x20)
        d0, d1 = struct.unpack_from("<II", e, 0)
        p1 = struct.unpack_from("<Q", e, 8)[0]
        d4, d5 = struct.unpack_from("<II", e, 16)
        p2 = struct.unpack_from("<Q", e, 24)[0]
        tag = "  <<<" if d0 in (13, 14) else ""
        print(f"i={i:2d} key={d0:3d} [4]={d1:#010x}({d1}) p1={p1:#x} [0x10]={d4:#x}({d4}) [0x14]={d5:#x} p2={p2:#x}{tag}")
