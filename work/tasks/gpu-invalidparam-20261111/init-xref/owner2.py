#!/usr/bin/env python3
# указатели на диапазон 0x14014c840..0x14014c870 в бинаре + indirect call sites внутри DDI2934b0..294858 и получение ctx в 2c9eb0
import re, struct
DIS = r"C:/elish-pc/work/tasks/gpu-invalidparam-20261111/trace/full.disasm.txt"
BIN = r"C:/elish-pc/work/dev/signed/qcdxkm8250-s4a-p1c.sys"
data = open(BIN, "rb").read()
print("== raw ptrs to 0x14014c840..870 ==")
for t in range(0x14014c840, 0x14014c871, 8):
    n = struct.pack("<Q", t)
    i = data.find(n)
    while i >= 0:
        print(f"  target {hex(t)} at file {hex(i)}")
        i = data.find(n, i+1)

lines = open(DIS, encoding="utf-8", errors="replace").read().splitlines()
def in_range(line, lo, hi):
    m = re.match(r"^(140[0-9a-f]+):", line)
    return m and lo <= int(m.group(1),16) <= hi

print("== blr/br/ldr из [x*,#imm] в DDI 2934b0..294858 ==")
for line in lines:
    if in_range(line, 0x1402934b0, 0x140294858):
        if re.search(r"\t(blr|br)\t", line) or re.search(r"\tldr\tx\d+, \[x\d+, #0x[0-9a-f]+\]", line):
            print(" ", line.strip())

print("== 2c9eb0: первые 40 строк + все ldr/str через x20 ==")
started = False; cnt = 0
for line in lines:
    if line.startswith("1402c9eb0:"):
        started = True
    if started:
        if cnt < 12 or "x20" in line:
            print(" ", line.rstrip())
        cnt += 1
        if cnt > 120: break
