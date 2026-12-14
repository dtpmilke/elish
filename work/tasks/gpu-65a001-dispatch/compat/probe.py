# -*- coding: utf-8 -*-
# compat probe: точные границы массивов 0x1b0c10/0x1b0ff0, diff записей, окружение 0x65a001
import struct, json

SYS = r"C:\elish-pc\work\dev\signed\qcdxkm8250-s4a-p1c.sys"
IMG = 0x140000000
# PE mapping from tables/RESULT.md (.data: RVA 0x19e000 -> raw 0x19b800)
def rva2off(rva):
    if 0x19e000 <= rva < 0x25e000:
        return rva - 0x19e000 + 0x19b800
    if 0x25e000 <= rva:
        return rva - 0x25e000 + 0x1ca000
    raise ValueError(hex(rva))

d = open(SYS, "rb").read()

def rd(rva, n):
    o = rva2off(rva)
    return d[o:o+n]

def q(rva): return struct.unpack("<Q", rd(rva, 8))[0]

# 1) окрестность дескрипторов: 0x1bbe68..0x1bbeb8
print("== descriptor neighbourhood ==")
for rva in range(0x1bbe68, 0x1bbeb8, 8):
    print(hex(rva), hex(q(rva)))

# 2) формат массива: count из дескриптора
for desc_rva, name in ((0x1bbe88, "A"), (0x1bbe98, "B")):
    cnt = struct.unpack("<I", rd(desc_rva, 4))[0]
    pad = struct.unpack("<I", rd(desc_rva + 4, 4))[0]
    ptr = q(desc_rva + 8)
    print(f"desc {name} @{hex(desc_rva)}: count={cnt} (0x{cnt:x}) pad={pad:#x} ptr={ptr:#x} size={cnt*0x20:#x}")

# 3) дамп записей обоих массивов (key = первый dword), diff
def entries(base_va):
    out = []
    base_rva = base_va - IMG
    for i in range(25):
        e = rd(base_rva + i*0x20, 0x20)
        out.append({
            "i": i,
            "key32": struct.unpack("<I", e[0:4])[0],
            "hi32": struct.unpack("<I", e[4:8])[0],
            "p1": hex(struct.unpack("<Q", e[8:16])[0]),
            "f16": hex(struct.unpack("<I", e[16:20])[0]),
            "f20": hex(struct.unpack("<I", e[20:24])[0]),
            "p2": hex(struct.unpack("<Q", e[24:32])[0]),
        })
    return out

A = entries(0x1401b0c10)
B = entries(0x1401b0ff0)
print("== entries A (RVA 0x1b0c10) ==")
for e in A: print(e)
print("== entries B (RVA 0x1b0ff0) ==")
for e in B: print(e)
print("== diffs ==")
nd = 0
for a, b in zip(A, B):
    if a != b:
        nd += 1
        print("idx", a["i"], "A:", a, "B:", b)
print("differing entries:", nd, "of 25")

# байтовый diff по фактическому размеру 25*0x20 = 0x320
rawA = rd(0x1b0c10, 0x320)
rawB = rd(0x1b0ff0, 0x320)
offs = [i for i in range(0x320) if rawA[i] != rawB[i]]
print("byte diff ranges in 0x320:", end=" ")
if offs:
    ranges = []
    s = p = offs[0]
    for o in offs[1:]:
        if o == p + 1: p = o
        else: ranges.append((s, p)); s = p = o
    ranges.append((s, p))
    print([f"{s:#x}-{p:#x}" for s, p in ranges])
else:
    print("identical")

# что идёт сразу после массивов (проверка границ): base+count*0x20
print("== bytes right after A (0x1b0c10+0x320=0x1b0f30) ==")
for rva in range(0x1b0f30, 0x1b0f70, 8):
    print(hex(rva), hex(q(rva)))
print("== bytes right after B (0x1b0ff0+0x320=0x1b1310) ==")
for rva in range(0x1b1310, 0x1b1350, 8):
    print(hex(rva), hex(q(rva)))
# есть ли ещё дескрипторы, указывающие на A/B или между ними
print("== pointers into A/B ranges anywhere in .data ==")
data = rd(0x19e000, 0x25e000 - 0x19e000)
for target, name in ((0x1401b0c10, "A"), (0x1401b0ff0, "B")):
    needle = struct.pack("<Q", target)
    pos = 0
    hits = []
    while True:
        p = data.find(needle, pos)
        if p < 0: break
        hits.append(hex(0x19e000 + p))
        pos = p + 1
    print(name, "pointed from:", hits)
