#!/usr/bin/env python3
# analyze3.py - литерал c000000d, головы функций 0x1aff8/0x1bfe0, кто берёт адрес 0x1bfe0
import re, struct, os

OUTDIR = os.path.dirname(os.path.abspath(__file__))
BIN = r"C:/elish-pc/work/dev/signed/qcdxkm8250-s4a-p1c.sys"
data = open(BIN,"rb").read()
peoff = struct.unpack_from("<I", data, 0x3C)[0]
nsec = struct.unpack_from("<H", data, peoff+6)[0]
seco = peoff + 0x18 + struct.unpack_from("<H", data, peoff+0x14)[0]
secs = {}
for i in range(nsec):
    o = seco + i*40
    name = data[o:o+8].rstrip(b"\x00").decode()
    vsz, va, rsz, rptr = struct.unpack_from("<IIII", data, o+8)
    secs[name] = (va, vsz, rptr, rsz)
def rva2file(rva):
    for va,vsz,rp,rsz in secs.values():
        if va <= rva < va+rsz: return rp + (rva-va)
    return None

# 1. литерал c000000d
pat_lit = b"\x0d\x00\x00\xc0"
locs = []
i = data.find(pat_lit)
while i != -1:
    # file->rva
    for va,vsz,rp,rsz in secs.values():
        if rp <= i < rp+rsz:
            locs.append(va + (i-rp)); break
    i = data.find(pat_lit, i+1)
print("литерал c000000d RVA:", [hex(x) for x in locs])

pat = re.compile(r"^\s*([0-9a-f]+):\s+(\S+)\s*(.*)$")
def load(fname):
    ins=[]
    for line in open(os.path.join(OUTDIR,fname),encoding="utf-8"):
        m=pat.match(line)
        if m: ins.append((int(m.group(1),16)-0x140000000,m.group(2),m.group(3).strip()))
    return ins
text = load("text-disasm.txt"); page = load("page-disasm.txt"); allins = text+page

# ссылки ldr literal на эти RVA
for L in locs:
    tgt = f"0x{0x140000000+L:x}"
    refs = [(rva,op,rest) for rva,op,rest in allins if op in ("ldr","ldrsw") and rest.split(",")[-1].strip().startswith(tgt)]
    print(f"refs на литерал {L:#x}:", [(hex(r),rest) for r,_,rest in refs[:10]])

# 2. головы функций
def dump(ins, a, b, fname):
    with open(os.path.join(OUTDIR,fname),"w",encoding="utf-8") as f:
        for rva,op,rest in ins:
            if a <= rva < b: f.write(f"{rva:08x}  {op:8s} {rest}\n")
dump(text, 0x1aff8, 0x1b060, "head-1aff8.txt")
dump(text, 0x1bfe0, 0x1c090, "head-1bfe0.txt")

# 3. кто берёт адрес 0x1bfe0 (adrp+add) — ищем add с #0xbfe0
cand = [(rva,op,rest) for rva,op,rest in allins if op=="add" and "#0xbfe0" in rest]
print("add #0xbfe0:", [(hex(r),rest) for r,_,rest in cand])
# также прямые bl на функцию-хозяина хита 0x1b218 (0x1aff8): caller 0x1d280 - кто вызывает 0x1d280?
bls = [(rva,rest) for rva,op,rest in allins if op=="bl"]
for name,t in [("0x1d280",0x1d280),("0x1d3e0",0x1d3e0)]:
    cs=[hex(r) for r,rest in bls if rest.startswith(f"0x{0x140000000+t:x}")]
    print(f"callers {name}:", cs[:10])
print("done")
