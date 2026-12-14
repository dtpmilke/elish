#!/usr/bin/env python3
# xref для 0x1402c9eb0: adrp+add пары в дизасме + сырые указатели в бинаре
import re, struct, sys

TARGET = 0x1402c9eb0
DIS = r"C:/elish-pc/work/tasks/gpu-invalidparam-20261111/trace/full.disasm.txt"
BIN = r"C:/elish-pc/work/dev/signed/qcdxkm8250-s4a-p1c.sys"

# 1) adrp/add пары из дизасма
adrp_re = re.compile(r"^([0-9a-f]+):\s+([0-9a-f]{8})\s+\tadrp\tx(\d+), 0x([0-9a-f]+)")
add_re = re.compile(r"^([0-9a-f]+):.*\tadd\tx(\d+), x(\d+), #0x([0-9a-f]+)")
# общий: любой адрес вида 1402c9xxx, чтобы поймать и b/bl/tailcall
hits_branch = []
last_adrp = {}  # reg -> (page, line)
found_adrp_add = []
with open(DIS, encoding="utf-8", errors="replace") as f:
    for ln, line in enumerate(f, 1):
        m = adrp_re.search(line)
        if m:
            last_adrp[int(m.group(3))] = (int(m.group(4), 16), ln, line.rstrip())
        a = add_re.search(line)
        if a:
            reg = int(a.group(2)); src = int(a.group(3)); imm = int(a.group(4), 16)
            if src in last_adrp:
                page, pl, pline = last_adrp[src]
                if page + imm == TARGET:
                    found_adrp_add.append((pl, pline, ln, line.rstrip()))
        if "\tbl\t" in line or "\tb\t" in line:
            if "1402c9eb0" in line:
                hits_branch.append((ln, line.rstrip()))

print("== direct b/bl to 1402c9eb0 ==", len(hits_branch))
for h in hits_branch: print(h)
print("== adrp+add == 1402c9eb0 ==", len(found_adrp_add))
for x in found_adrp_add: print(x)

# 2) сырые 8-байт указатели в бинаре (VA = file_off + imagebase delta нужен; просто ищем LE-значение)
data = open(BIN, "rb").read()
needle = struct.pack("<Q", TARGET)
offs = []
i = 0
while True:
    j = data.find(needle, i)
    if j < 0: break
    offs.append(j); i = j + 1
print("== raw 0x1402c9eb0 pointers in PE ==", [hex(o) for o in offs])
# RVA: нужен маппинг; выведем также image base из PE
e_lfanew = struct.unpack("<I", data[0x3c:0x40])[0]
imgbase = struct.unpack("<Q", data[e_lfanew+0x30:e_lfanew+0x38])[0]
print("imagebase:", hex(imgbase))
for o in offs:
    print(f"  file_off {hex(o)} -> VA {hex(imgbase+o)} (если .data 1:1)")
