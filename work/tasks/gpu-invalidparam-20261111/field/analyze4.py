#!/usr/bin/env python3
# analyze4.py - пролог bigfn 0x1bfe0, место вызова 0x1aff8 из 0x1d280, кто вызывает bigfn (указатель/adrp)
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

# 8-байтный указатель на 0x14001bfe0 и 0x14001aff8
for name, ptr in [("bigfn", 0x14001bfe0), ("init1180", 0x14001aff8)]:
    b = struct.pack("<Q", ptr)
    i = data.find(b); found=[]
    while i != -1:
        for va,vsz,rp,rsz in secs.values():
            if rp <= i < rp+rsz: found.append(va+(i-rp)); break
        i = data.find(b, i+1)
    print(name, "ptr RVA:", [hex(x) for x in found])

pat = re.compile(r"^\s*([0-9a-f]+):\s+(\S+)\s*(.*)$")
def load(fname):
    ins=[]
    for line in open(os.path.join(OUTDIR,fname),encoding="utf-8"):
        m=pat.match(line)
        if m: ins.append((int(m.group(1),16)-0x140000000,m.group(2),m.group(3).strip()))
    return ins
text = load("text-disasm.txt"); page=load("page-disasm.txt"); allins=text+page

with open(os.path.join(OUTDIR,"bigfn-detail.txt"),"w",encoding="utf-8") as f:
    f.write("=== пролог bigfn 0x1bfe0 ===\n")
    for rva,op,rest in text:
        if 0x1bfe0 <= rva < 0x1c0a0: f.write(f"{rva:08x}  {op:8s} {rest}\n")
    f.write("\n=== 0x1d230..0x1d2c0 (вызов 0x1aff8 из bigfn) ===\n")
    for rva,op,rest in text:
        if 0x1d230 <= rva < 0x1d2c0: f.write(f"{rva:08x}  {op:8s} {rest}\n")
    f.write("\n=== 0x1ce00..0x1cea0 (второй вызов 0x1def8 @0x1ce4c) ===\n")
    for rva,op,rest in text:
        if 0x1cdd0 <= rva < 0x1cea0: f.write(f"{rva:08x}  {op:8s} {rest}\n")

# adrp/add на 0x1bfe0: adrp 0x14001b000 / add #0xfe0
cand=[(rva,rest) for rva,op,rest in allins if op=="add" and "#0xfe0" in rest]
print("add #0xfe0:", [(hex(r),t) for r,t in cand][:10])
# ldr указателя bigfn из таблицы
print("done")
