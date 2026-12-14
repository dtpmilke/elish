#!/usr/bin/env python3
# финальная проверка: ldr [,#0x800-0x8ff] после adrp 14014c000; raw ptrs 0x14014c810..0x14014c900
import re, struct
DIS = r"C:/elish-pc/work/tasks/gpu-invalidparam-20261111/trace/full.disasm.txt"
BIN = r"C:/elish-pc/work/dev/signed/qcdxkm8250-s4a-p1c.sys"
data = open(BIN, "rb").read()
lines = open(DIS, encoding="utf-8", errors="replace").read().splitlines()
adrp_re = re.compile(r"^(140[0-9a-f]+): [0-9a-f]{8} +\tadrp\tx(\d+), 0x14014c000")
ldr_re = re.compile(r"^(140[0-9a-f]+):.*\tldr\tx(\d+), \[x(\d+), #0x([0-9a-f]+)\]")
pending = {}
print("== adrp->ldr [,#0x800-0x8ff] ==")
for i, line in enumerate(lines):
    m = adrp_re.match(line)
    if m: pending[int(m.group(2))] = i; continue
    a = ldr_re.match(line)
    if a and int(a.group(3)) in pending:
        off = int(a.group(4), 16)
        if 0x800 <= off <= 0x8ff:
            print(f"  {a.group(1)}: ldr x{a.group(2)}, [x{a.group(3)}, #0x{off:x}]")
        pending.pop(int(a.group(3)), None)
print("== raw ptrs 0x14014c810..0x14014c8ff ==")
for t in range(0x14014c810, 0x14014c900, 8):
    i = data.find(struct.pack("<Q", t))
    while i >= 0:
        print(f"  target {hex(t)} at file {hex(i)}")
        i = data.find(struct.pack("<Q", t), i+1)
print("done")
