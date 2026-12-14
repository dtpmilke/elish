#!/usr/bin/env python3
# Все adrp 0x14014c000 + ближайший add offset; сырой указатель на 0x14014c858
import re, struct
DIS = r"C:/elish-pc/work/tasks/gpu-invalidparam-20261111/trace/full.disasm.txt"
BIN = r"C:/elish-pc/work/dev/signed/qcdxkm8250-s4a-p1c.sys"
adrp_re = re.compile(r"^140[0-9a-f]+: [0-9a-f]{8} +\tadrp\tx(\d+), 0x14014c000")
add_re = re.compile(r"^140[0-9a-f]+:.*\tadd\tx(\d+), x(\d+), #0x([0-9a-f]+)")
lines = open(DIS, encoding="utf-8", errors="replace").read().splitlines()
pending = {}
for i, line in enumerate(lines):
    m = adrp_re.match(line)
    if m:
        pending[int(m.group(1))] = i
        continue
    a = add_re.match(line)
    if a and int(a.group(2)) in pending:
        off = int(a.group(3), 16)
        if 0x800 <= off <= 0x8ff:
            print(f"OFF 0x{off:x} @line {i+1}: {line.strip()} (adrp line {pending[int(a.group(2))]+1})")
        pending.pop(int(a.group(2)), None)

data = open(BIN, "rb").read()
needle = struct.pack("<Q", 0x14014c858)
i = 0; hits = []
while True:
    j = data.find(needle, i)
    if j < 0: break
    hits.append(hex(j)); i = j+1
print("raw ptr to 0x14014c858 at file offs:", hits)
